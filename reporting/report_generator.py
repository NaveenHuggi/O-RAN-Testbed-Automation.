#!/usr/bin/env python3
"""
Report Generator for O-RAN Testbed Performance Reports
Main orchestrator that executes scenarios, collects data, performs analysis, and generates reports
"""

import os
import sys
import signal
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List
import json

from utils import (
    load_config,
    setup_logging,
    create_timestamped_dir,
    save_json
)
from data_collector import DataCollector
from metrics_analyzer import MetricsAnalyzer
from visualization import Visualizer
from scenario_executor import ScenarioExecutor


class ReportGenerator:
    """Generate comprehensive performance reports for O-RAN testbed"""
    
    def __init__(self, config_path: str = "reporting/config.yaml"):
        """Initialize report generator"""
        self.config = load_config(config_path)
        self.logger = setup_logging(self.config)
        
        self.logger.info("=" * 60)
        self.logger.info("O-RAN Testbed Performance Report Generator")
        self.logger.info("=" * 60)
        
        # Initialize components
        self.data_collector = DataCollector(self.config, self.logger)
        self.metrics_analyzer = MetricsAnalyzer(self.config,  self.logger)
        self.scenario_executor = ScenarioExecutor(self.config, self.logger)
        
        # Create output directory
        output_base = Path(self.config['system']['testbed_root']) / self.config['report']['output_dir']
        self.report_dir = create_timestamped_dir(str(output_base), 'report')
        
        self.visualizer = Visualizer(self.config, self.logger, str(self.report_dir / 'charts'))
        
        self.logger.info(f"Report output directory: {self.report_dir}")
        
        # Results storage
        self.scenario_results = {}
        
        # Setup signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, sig, frame):
        """Handle interrupt signals"""
        self.logger.warning("Interrupt received, cleaning up...")
        self.scenario_executor.cleanup_all_processes()
        sys.exit(1)
    
    def run_scenario(self, scenario_name: str) -> Dict[str, Any]:
        """Run a single scenario and collect results"""
        scenario_config = self.config['scenarios'].get(scenario_name)
        
        if not scenario_config:
            self.logger.error(f"Scenario '{scenario_name}' not found in configuration")
            return {'success': False, 'error': 'Scenario not found'}
        
        # Execute scenario
        execution_result = self.scenario_executor.execute_scenario(scenario_name, scenario_config)
        
        if not execution_result.get('success'):
            return execution_result
        
        # Collect data for this scenario
        start_time = execution_result['start_time']
        end_time = execution_result['end_time']
        
        data = self.data_collector.collect_all_data(start_time, end_time)
        
        # Analyze data
        analysis = {}
        
        if data['kpi_metrics'] is not None:
            analysis['kpi'] = self.metrics_analyzer.analyze_kpi_metrics(data['kpi_metrics'])
        
        if data['drift_events'] is not None or data['kpi_metrics'] is not None:
            analysis['drift_detection'] = self.metrics_analyzer.analyze_drift_detection(
                data['drift_events'],
                data['kpi_metrics']
            )
        
        if data['ric_actions'] is not None:
            analysis['ric_actions'] = self.metrics_analyzer.analyze_ric_actions(data['ric_actions'])
        
        if data['jfi_history'] is not None or data['ue_fairness'] is not None:
            analysis['fairness'] = self.metrics_analyzer.analyze_fairness(
                data['jfi_history'],
                data['ue_fairness']
            )
        
        # Calculate overall score
        score = self.metrics_analyzer.calculate_scenario_score(analysis)
        
        # Generate charts
        charts = self.visualizer.generate_all_charts(scenario_name, data)
        
        # Store results
        result = {
            'execution': execution_result,
            'data': data,
            'analysis': analysis,
            'charts': charts,
            'score': score
        }
        
        self.scenario_results[scenario_name] = result
        
        # Save scenario data
        self.data_collector.export_data_to_csv(str(self.report_dir / 'data' / scenario_name))
        
        return result
    
    def run_all_scenarios(self, scenario_list: List[str] = None):
        """Run all configured scenarios"""
        if scenario_list is None:
            scenario_list = list(self.config['scenarios'].keys())
        
        self.logger.info(f"Running {len(scenario_list)} scenarios: {', '.join(scenario_list)}")
        
        for i, scenario_name in enumerate(scenario_list, 1):
            self.logger.info("")
            self.logger.info(f"[{i}/{len(scenario_list)}] Starting scenario: {scenario_name}")
            
            result = self.run_scenario(scenario_name)
            
            if result.get('success'):
                self.logger.info(f"✓ Scenario '{scenario_name}' completed (Score: {result.get('score', 0):.1f}/100)")
            else:
                self.logger.error(f"✗ Scenario '{scenario_name}' failed: {result.get('error', 'Unknown error')}")
        
        # Cleanup testbed after all scenarios
        self.scenario_executor.cleanup_all_processes()
    
    def generate_comparison_charts(self):
        """Generate comparison charts across scenarios"""
        self.logger.info("Generating cross-scenario comparison charts...")
        
        # Box plots for key metrics
        self.visualizer.plot_statistics_boxplot(self.scenario_results, 'downlink_throughput')
        self.visualizer.plot_statistics_boxplot(self.scenario_results, 'uplink_throughput')
        self.visualizer.plot_statistics_boxplot(self.scenario_results, 'prb_utilization')
        
        # Bar chart comparison
        self.visualizer.plot_scenario_comparison_bar(self.scenario_results)
    
    def generate_html_report(self):
        """Generate HTML report"""
        self.logger.info("Generating HTML report...")
        
        from jinja2 import Environment, FileSystemLoader, select_autoescape
        
        # Setup Jinja2 environment
        template_dir = Path(__file__).parent / 'report_templates'
        if not template_dir.exists():
            template_dir = Path('reporting/report_templates')
        
        env = Environment(
            loader=FileSystemLoader(str(template_dir)),
            autoescape=select_autoescape(['html', 'xml'])
        )
        
        # Load template
        try:
            template = env.get_template('report.html')
        except Exception as e:
            self.logger.error(f"Error loading template: {str(e)}")
            # Create a simple template if not found
            self._create_simple_report()
            return
        
        # Prepare data for template
        report_data = {
            'title': self.config['report']['title'],
            'generation_time': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'scenarios': self.scenario_results,
            'comparison': self.metrics_analyzer.compare_scenarios(self.scenario_results),
            'config': self.config
        }
        
        # Render template
        html_content = template.render(**report_data)
        
        # Save HTML report
        report_path = self.report_dir / 'index.html'
        with open(report_path, 'w') as f:
            f.write(html_content)
        
        self.logger.info(f"✓ HTML report generated: {report_path}")
        
        return str(report_path)
    
    def _create_simple_report(self):
        """Create a simple text-based report if template is not available"""
        report_path = self.report_dir / 'report.txt'
        
        with open(report_path, 'w') as f:
            f.write("O-RAN Testbed Performance Report\n")
            f.write("=" * 80 + "\n\n")
            f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            
            for scenario_name, result in self.scenario_results.items():
                f.write(f"\nScenario: {scenario_name}\n")
                f.write("-" * 80 + "\n")
                f.write(f"Score: {result.get('score', 0):.1f}/100\n")
                
                analysis = result.get('analysis', {})
                if 'kpi' in analysis:
                    f.write("\nKPI Analysis:\n")
                    kpi = analysis['kpi']
                    if 'throughput' in kpi:
                        f.write(f"  DL Throughput (mean): {kpi['throughput'].get('downlink', {}).get('mean', 'N/A')} kbps\n")
                        f.write(f"  UL Throughput (mean): {kpi['throughput'].get('uplink', {}).get('mean', 'N/A')} kbps\n")
                
                f.write("\n")
        
        self.logger.info(f"✓ Simple text report generated: {report_path}")
    
    def save_results_json(self):
        """Save results to JSON file"""
        results_path = self.report_dir / 'results.json'
        
        # Prepare data (remove non-serializable objects)
        results_data = {}
        for scenario_name, result in self.scenario_results.items():
            results_data[scenario_name] = {
                'score': result.get('score'),
                'execution': {
                    'start_time': str(result['execution']['start_time']),
                    'end_time': str(result['execution']['end_time']),
                    'duration': result['execution']['duration']
                },
                'analysis': result.get('analysis', {}),
                'charts': result.get('charts', {})
            }
        
        save_json(results_data, str(results_path), self.logger)
        
        return str(results_path)
    
    def generate_report(self, scenario_list: List[str] = None):
        """Main entry point: run scenarios and generate complete report"""
        start_time = datetime.now()
        
        try:
            # Run all scenarios
            self.run_all_scenarios(scenario_list)
            
            # Generate comparison visualizations
            if len(self.scenario_results) > 1:
                self.generate_comparison_charts()
            
            # Generate HTML report
            self.generate_html_report()
            
            # Save JSON results
            self.save_results_json()
            
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            self.logger.info("")
            self.logger.info("=" * 60)
            self.logger.info("REPORT GENERATION COMPLETE")
            self.logger.info("=" * 60)
            self.logger.info(f"Total execution time: {duration:.1f} seconds ({duration/60:.1f} minutes)")
            self.logger.info(f"Report directory: {self.report_dir}")
            self.logger.info(f"  - HTML report: {self.report_dir / 'index.html'}")
            self.logger.info(f"  - JSON results: {self.report_dir / 'results.json'}")
            self.logger.info(f"  - Charts: {self.report_dir / 'charts'}")
            self.logger.info(f"  - Data: {self.report_dir / 'data'}")
            self.logger.info("=" * 60)
            
            return str(self.report_dir)
        
        except Exception as e:
            self.logger.error(f"Error generating report: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            raise
        
        finally:
            # Ensure cleanup
            self.scenario_executor.cleanup_all_processes()


def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description='O-RAN Testbed Performance Report Generator')
    parser.add_argument('--config', type=str, default='reporting/config.yaml',
                        help='Path to configuration file')
    parser.add_argument('--scenarios', type=str, nargs='+',
                        help='List of scenarios to run (default: all)')
    
    args = parser.parse_args()
    
    try:
        generator = ReportGenerator(args.config)
        generator.generate_report(args.scenarios)
    
    except KeyboardInterrupt:
        print("\nInterrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"Error: {str(e)}")
        sys.exit(1)


if __name__ == '__main__':
    main()
