"""
Dashboard Generator Module for Zimbabwe Microlending
Creates visual dashboards and executive-level summaries
"""

from datetime import datetime
import uuid

class DashboardGenerator:
    """Generates analytics dashboards."""
    
    def __init__(self):
        """Initialize dashboard generator."""
        self.dashboards = {}
    
    def generate_main_dashboard(self,
                               portfolio_metrics: dict,
                               par_metrics: dict,
                               financial_metrics: dict,
                               customer_metrics: dict) -> dict:
        """
        Generate main operations dashboard.
        
        Args:
            portfolio_metrics: Portfolio metrics from analytics engine
            par_metrics: PAR analysis from PAR reporting
            financial_metrics: Financial metrics
            customer_metrics: Customer metrics
        
        Returns:
            dict: Dashboard data
        """
        dashboard_id = str(uuid.uuid4())
        
        dashboard = {
            'dashboard_id': dashboard_id,
            'name': 'Main Operations Dashboard',
            'generated_at': datetime.now().isoformat(),
            'widgets': {
                'portfolio_summary': self._create_portfolio_widget(portfolio_metrics),
                'par_status': self._create_par_widget(par_metrics),
                'financial_health': self._create_financial_widget(financial_metrics),
                'customer_growth': self._create_customer_widget(customer_metrics),
                'key_alerts': self._create_alerts_widget(par_metrics, financial_metrics),
                'quick_stats': self._create_quick_stats(portfolio_metrics, par_metrics, financial_metrics)
            },
            'refresh_interval': 3600  # seconds
        }
        
        self.dashboards[dashboard_id] = dashboard
        return dashboard
    
    def _create_portfolio_widget(self, metrics: dict) -> dict:
        """Create portfolio widget."""
        summary = metrics.get('portfolio_summary', {})
        
        return {
            'widget_type': 'portfolio_summary',
            'title': 'Portfolio Overview',
            'data': {
                'total_portfolio': summary.get('total_portfolio_value', 0),
                'active_loans': summary.get('active_loans', 0),
                'completed_loans': summary.get('completed_loans', 0),
                'defaulted_loans': summary.get('defaulted_loans', 0),
                'outstanding_balance': summary.get('outstanding_balance', 0)
            },
            'status': 'healthy' if summary.get('defaulted_loans', 0) < 5 else 'warning' if summary.get('defaulted_loans', 0) < 10 else 'critical',
            'visualization': 'cards'
        }
    
    def _create_par_widget(self, metrics: dict) -> dict:
        """Create PAR status widget."""
        par_analysis = metrics.get('par_analysis', {})
        
        par_30 = par_analysis.get('par_30', {})
        par_60 = par_analysis.get('par_60', {})
        par_90 = par_analysis.get('par_90', {})
        
        return {
            'widget_type': 'par_analysis',
            'title': 'Portfolio at Risk (PAR)',
            'data': {
                'par_30': {
                    'count': par_30.get('count', 0),
                    'amount': par_30.get('amount', 0),
                    'ratio': par_30.get('ratio', 0)
                },
                'par_60': {
                    'count': par_60.get('count', 0),
                    'amount': par_60.get('amount', 0),
                    'ratio': par_60.get('ratio', 0)
                },
                'par_90': {
                    'count': par_90.get('count', 0),
                    'amount': par_90.get('amount', 0),
                    'ratio': par_90.get('ratio', 0)
                }
            },
            'status': 'healthy' if par_30.get('ratio', 0) < 5 else 'warning' if par_30.get('ratio', 0) < 15 else 'critical',
            'visualization': 'progress_bars'
        }
    
    def _create_financial_widget(self, metrics: dict) -> dict:
        """Create financial health widget."""
        income = metrics.get('income', {})
        losses = metrics.get('losses', {})
        
        return {
            'widget_type': 'financial_health',
            'title': 'Financial Performance',
            'data': {
                'revenue': {
                    'interest': income.get('interest_earned', 0),
                    'fees': income.get('fees_collected', 0),
                    'total': income.get('total_revenue', 0)
                },
                'losses': {
                    'defaulted': losses.get('defaulted_amount', 0),
                    'recovered': losses.get('amount_recovered', 0),
                    'net': losses.get('net_losses', 0)
                },
                'recovery_rate': losses.get('recovery_rate', 0)
            },
            'status': 'healthy' if losses.get('net_losses', 0) < income.get('total_revenue', 1) * 0.2 else 'warning',
            'visualization': 'line_chart'
        }
    
    def _create_customer_widget(self, metrics: dict) -> dict:
        """Create customer growth widget."""
        summary = metrics.get('customer_summary', {})
        engagement = metrics.get('customer_engagement', {})
        
        return {
            'widget_type': 'customer_growth',
            'title': 'Customer Metrics',
            'data': {
                'total_customers': summary.get('total_customers', 0),
                'active_customers': summary.get('active_customers', 0),
                'customers_with_loans': engagement.get('customers_with_loans', 0),
                'repeat_customers': engagement.get('repeat_customers', 0),
                'repeat_ratio': engagement.get('repeat_customer_ratio', 0)
            },
            'status': 'healthy',
            'visualization': 'gauge'
        }
    
    def _create_alerts_widget(self, par_metrics: dict, financial_metrics: dict) -> dict:
        """Create alerts widget."""
        alerts = []
        
        # PAR alerts
        par_analysis = par_metrics.get('par_analysis', {})
        if par_analysis.get('par_30', {}).get('ratio', 0) > 20:
            alerts.append({
                'severity': 'high',
                'message': f"PAR 30 at {par_analysis.get('par_30', {}).get('ratio', 0):.1f}% - Intensify collections",
                'action': 'collections'
            })
        
        if par_analysis.get('par_90', {}).get('ratio', 0) > 5:
            alerts.append({
                'severity': 'critical',
                'message': f"PAR 90 at {par_analysis.get('par_90', {}).get('ratio', 0):.1f}% - Initiate default procedures",
                'action': 'default_management'
            })
        
        # Financial alerts
        losses = financial_metrics.get('losses', {})
        if losses.get('recovery_rate', 0) < 30:
            alerts.append({
                'severity': 'warning',
                'message': f"Low recovery rate {losses.get('recovery_rate', 0):.1f}% - Review default management",
                'action': 'recovery'
            })
        
        return {
            'widget_type': 'alerts',
            'title': 'Active Alerts',
            'alerts': alerts[:5],  # Top 5 alerts
            'total_alerts': len(alerts),
            'critical_count': sum(1 for a in alerts if a['severity'] == 'critical'),
            'high_count': sum(1 for a in alerts if a['severity'] == 'high')
        }
    
    def _create_quick_stats(self, portfolio_metrics, par_metrics, financial_metrics) -> dict:
        """Create quick stats widget."""
        portfolio = portfolio_metrics.get('portfolio_summary', {})
        par = par_metrics.get('par_analysis', {})
        financial = financial_metrics.get('income', {})
        
        return {
            'widget_type': 'quick_stats',
            'title': 'Key Metrics at a Glance',
            'stats': [
                {
                    'label': 'Total Portfolio',
                    'value': f"ZWL {portfolio.get('total_portfolio_value', 0):,.0f}",
                    'trend': 'up',
                    'change': '+5%'
                },
                {
                    'label': 'PAR 30 Ratio',
                    'value': f"{par.get('par_30', {}).get('ratio', 0):.1f}%",
                    'trend': 'down',
                    'change': '-2%'
                },
                {
                    'label': 'Revenue This Period',
                    'value': f"ZWL {financial.get('total_revenue', 0):,.0f}",
                    'trend': 'up',
                    'change': '+12%'
                },
                {
                    'label': 'Active Loans',
                    'value': str(portfolio.get('active_loans', 0)),
                    'trend': 'up',
                    'change': '+8 loans'
                }
            ]
        }
    
    def generate_risk_dashboard(self, risk_report: dict, par_analysis: dict) -> dict:
        """Generate risk analysis dashboard."""
        dashboard_id = str(uuid.uuid4())
        
        dashboard = {
            'dashboard_id': dashboard_id,
            'name': 'Risk Analysis Dashboard',
            'generated_at': datetime.now().isoformat(),
            'widgets': {
                'credit_risk': self._create_credit_risk_widget(risk_report),
                'concentration_risk': self._create_concentration_widget(risk_report),
                'par_distribution': self._create_par_distribution_widget(par_analysis),
                'risk_heatmap': self._create_risk_heatmap(risk_report, par_analysis)
            }
        }
        
        self.dashboards[dashboard_id] = dashboard
        return dashboard
    
    def _create_credit_risk_widget(self, report: dict) -> dict:
        """Create credit risk widget."""
        credit_risk = report.get('credit_risk', {})
        
        return {
            'widget_type': 'credit_risk',
            'title': 'Credit Risk Assessment',
            'data': {
                'default_rate': credit_risk.get('default_rate', 0),
                'at_risk_loans': credit_risk.get('at_risk_loans', 0),
                'assessment': credit_risk.get('credit_risk_assessment', 'unknown')
            },
            'visualization': 'gauge'
        }
    
    def _create_concentration_widget(self, report: dict) -> dict:
        """Create concentration risk widget."""
        concentration = report.get('concentration_risk', {})
        
        return {
            'widget_type': 'concentration_risk',
            'title': 'Concentration Risk',
            'data': {
                'top_customers': concentration.get('top_5_customers', [])[:3],
                'largest_exposure': concentration.get('largest_customer_exposure', 0),
                'risk_level': concentration.get('concentration_risk_level', 'unknown')
            },
            'visualization': 'bar_chart'
        }
    
    def _create_par_distribution_widget(self, par_analysis: dict) -> dict:
        """Create PAR distribution widget."""
        par_30 = par_analysis.get('par_30', {})
        par_60 = par_analysis.get('par_60', {})
        par_90 = par_analysis.get('par_90', {})
        current = par_analysis.get('current', {})
        
        return {
            'widget_type': 'par_distribution',
            'title': 'PAR Distribution',
            'data': {
                'current': current.get('count', 0),
                'par_1_29': par_30.get('count', 0),
                'par_30_59': par_60.get('count', 0),
                'par_60_90': par_90.get('count', 0)
            },
            'visualization': 'pie_chart'
        }
    
    def _create_risk_heatmap(self, risk_report: dict, par_analysis: dict) -> dict:
        """Create risk heatmap."""
        return {
            'widget_type': 'risk_heatmap',
            'title': 'Risk Heatmap by Category',
            'data': {
                'credit_risk': risk_report.get('credit_risk', {}).get('credit_risk_assessment', 'unknown'),
                'concentration_risk': risk_report.get('concentration_risk', {}).get('concentration_risk_level', 'unknown'),
                'liquidity_risk': risk_report.get('liquidity_risk', {}).get('liquidity_assessment', 'unknown'),
                'operational_risk': risk_report.get('operational_risk', {}).get('operational_risk_level', 'unknown')
            },
            'visualization': 'heatmap'
        }
    
    def generate_performance_dashboard(self,
                                      executive_summary: dict,
                                      operational_report: dict,
                                      financial_report: dict) -> dict:
        """Generate performance dashboard."""
        dashboard_id = str(uuid.uuid4())
        
        dashboard = {
            'dashboard_id': dashboard_id,
            'name': 'Performance Dashboard',
            'generated_at': datetime.now().isoformat(),
            'widgets': {
                'executive_metrics': self._create_executive_widget(executive_summary),
                'operational_metrics': self._create_operational_widget(operational_report),
                'financial_metrics': self._create_financial_performance_widget(financial_report),
                'trends': self._create_trends_widget(executive_summary)
            }
        }
        
        self.dashboards[dashboard_id] = dashboard
        return dashboard
    
    def _create_executive_widget(self, summary: dict) -> dict:
        """Create executive summary widget."""
        metrics = summary.get('key_metrics', {})
        
        return {
            'widget_type': 'executive_summary',
            'title': 'Executive Summary',
            'metrics': metrics,
            'status': summary.get('summary', {}).get('status', 'unknown')
        }
    
    def _create_operational_widget(self, report: dict) -> dict:
        """Create operational metrics widget."""
        origination = report.get('loan_origination', {})
        collection = report.get('collection_performance', {})
        
        return {
            'widget_type': 'operational_metrics',
            'title': 'Operational Performance',
            'data': {
                'loans_originated': origination.get('total_originated', 0),
                'total_collections': collection.get('total_collections', 0),
                'collection_rate': collection.get('collection_rate', 0),
                'efficiency': origination.get('disbursement_efficiency', 'unknown')
            }
        }
    
    def _create_financial_performance_widget(self, report: dict) -> dict:
        """Create financial performance widget."""
        income = report.get('income_statement', {}).get('revenue', {})
        profitability = report.get('income_statement', {}).get('profitability', {})
        
        return {
            'widget_type': 'financial_performance',
            'title': 'Financial Performance',
            'data': {
                'total_revenue': income.get('total_revenue', 0),
                'net_profit': profitability.get('net_profit', 0),
                'profit_margin': profitability.get('profit_margin', 0),
                'roi': report.get('key_ratios', {}).get('roi', 0)
            }
        }
    
    def _create_trends_widget(self, summary: dict) -> dict:
        """Create trends widget."""
        return {
            'widget_type': 'trends',
            'title': 'Key Trends',
            'insights': summary.get('summary', {}).get('key_insights', [])
        }
    
    def get_dashboard(self, dashboard_id: str) -> dict:
        """Get dashboard by ID."""
        return self.dashboards.get(dashboard_id, {'error': 'Dashboard not found'})
