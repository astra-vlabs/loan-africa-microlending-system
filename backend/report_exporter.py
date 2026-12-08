"""
Report Export Module for Zimbabwe Microlending
Generates PDF and Excel exports of analytics reports
"""

from datetime import datetime
import uuid

class ReportExporter:
    """Exports reports to various formats."""
    
    def __init__(self):
        """Initialize report exporter."""
        self.exports = {}
    
    def export_to_text(self, report: dict, format_type: str = 'executive_summary') -> dict:
        """
        Export report as formatted text.
        
        Args:
            report: Report data to export
            format_type: Type of report (executive_summary, operational, financial, risk, par)
        
        Returns:
            dict: Text-formatted report
        """
        export_id = str(uuid.uuid4())
        
        if format_type == 'executive_summary':
            text_content = self._format_executive_summary(report)
        elif format_type == 'operational':
            text_content = self._format_operational_report(report)
        elif format_type == 'financial':
            text_content = self._format_financial_report(report)
        elif format_type == 'par':
            text_content = self._format_par_report(report)
        elif format_type == 'risk':
            text_content = self._format_risk_report(report)
        else:
            text_content = str(report)
        
        export_record = {
            'export_id': export_id,
            'format': 'text',
            'report_type': format_type,
            'generated_at': datetime.now().isoformat(),
            'content': text_content,
            'file_size': len(text_content),
            'filename': f"{format_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        }
        
        self.exports[export_id] = export_record
        return export_record
    
    def _format_executive_summary(self, report: dict) -> str:
        """Format executive summary report as text."""
        content = f"""
{'='*80}
ZIMBABWE MICROLENDING SOLUTIONS - EXECUTIVE SUMMARY REPORT
{'='*80}

Report Date: {report.get('generated_at', 'N/A')}
Period: {report.get('period', 'N/A')}

{'-'*80}
KEY METRICS
{'-'*80}

Total Customers: {report.get('key_metrics', {}).get('total_customers', 0)}
Active Customers: {report.get('key_metrics', {}).get('active_customers', 0)}
Total Loans Originated: {report.get('key_metrics', {}).get('total_loans_originated', 0)}
Active Loans: {report.get('key_metrics', {}).get('active_loans', 0)}
Completed Loans: {report.get('key_metrics', {}).get('completed_loans', 0)}
Defaulted Loans: {report.get('key_metrics', {}).get('defaulted_loans', 0)}

{'-'*80}
PORTFOLIO METRICS
{'-'*80}

Total Portfolio Value: ZWL {report.get('portfolio_metrics', {}).get('total_portfolio_value', 0):,.2f}
Outstanding Balance: ZWL {report.get('portfolio_metrics', {}).get('outstanding_balance', 0):,.2f}
Completed Amount: ZWL {report.get('portfolio_metrics', {}).get('completed_amount', 0):,.2f}

{'-'*80}
PERFORMANCE RATIOS
{'-'*80}

Loan Completion Rate: {report.get('performance_ratios', {}).get('loan_completion_rate', 0):.2f}%
Loan Default Rate: {report.get('performance_ratios', {}).get('loan_default_rate', 0):.2f}%
Payment Success Rate: {report.get('performance_ratios', {}).get('payment_success_rate', 0):.2f}%

{'-'*80}
PORTFOLIO STATUS
{'-'*80}

Status: {report.get('summary', {}).get('status', 'Unknown').upper()}

Key Insights:
"""
        for insight in report.get('summary', {}).get('key_insights', []):
            content += f"\n• {insight}"
        
        content += f"""

{'-'*80}
RECOMMENDATIONS
{'-'*80}

1. Continue monitoring portfolio performance
2. Maintain current collection strategies
3. Review underwriting criteria quarterly
4. Strengthen default management procedures

{'='*80}
Report Generated: {datetime.now().strftime('%d %B %Y, %H:%M:%S')}
{'='*80}
"""
        return content
    
    def _format_operational_report(self, report: dict) -> str:
        """Format operational report as text."""
        origination = report.get('loan_origination', {})
        collection = report.get('collection_performance', {})
        customer = report.get('customer_management', {})
        
        content = f"""
{'='*80}
ZIMBABWE MICROLENDING SOLUTIONS - OPERATIONAL REPORT
{'='*80}

Generated: {report.get('generated_at', 'N/A')}

{'-'*80}
LOAN ORIGINATION
{'-'*80}

Total Originated: {origination.get('total_originated', 0)}
Average Loan Size: ZWL {origination.get('average_loan_size', 0):,.2f}
Disbursement Efficiency: {origination.get('disbursement_efficiency', 'N/A')}

Status Distribution:
"""
        for status, count in origination.get('status_distribution', {}).items():
            content += f"\n  • {status}: {count} loans"
        
        content += f"""

{'-'*80}
COLLECTION PERFORMANCE
{'-'*80}

Total Collections: ZWL {collection.get('total_collections', 0):,.2f}
Collection Rate: {collection.get('collection_rate', 0):.2f}%

Payment Methods Used:
"""
        for method, count in collection.get('payment_methods_used', {}).items():
            amount = collection.get('payment_method_breakdown', {}).get(method, 0)
            content += f"\n  • {method}: {count} payments (ZWL {amount:,.2f})"
        
        content += f"""

{'-'*80}
CUSTOMER MANAGEMENT
{'-'*80}

New Customers Acquired: {customer.get('new_customers_acquired', 0)}
Total Active Customers: {customer.get('total_active_customers', 0)}
Retention Potential: {customer.get('customer_retention_potential', 'N/A')}

{'-'*80}
OPERATIONAL EFFICIENCY
{'-'*80}

Loans Processed: {report.get('operational_efficiency', {}).get('loans_processed', 0)}
Average Processing Days: {report.get('operational_efficiency', {}).get('average_processing_days', 0)}
On-Time Payment Rate: {report.get('operational_efficiency', {}).get('on_time_payment_rate', 'N/A')}
Portfolio Quality: {report.get('operational_efficiency', {}).get('outstanding_loan_portfolio_quality', 'N/A')}

{'='*80}
"""
        return content
    
    def _format_financial_report(self, report: dict) -> str:
        """Format financial report as text."""
        income = report.get('income_statement', {}).get('revenue', {})
        expenses = report.get('income_statement', {}).get('expenses', {})
        profit = report.get('income_statement', {}).get('profitability', {})
        
        content = f"""
{'='*80}
ZIMBABWE MICROLENDING SOLUTIONS - FINANCIAL REPORT
{'='*80}

Generated: {report.get('generated_at', 'N/A')}

{'-'*80}
INCOME STATEMENT
{'-'*80}

REVENUE:
  Interest Income:           ZWL {income.get('interest_income', 0):>15,.2f}
  Fees Income:               ZWL {income.get('fees_income', 0):>15,.2f}
  Total Revenue:             ZWL {income.get('total_revenue', 0):>15,.2f}

EXPENSES:
  Operational Costs:         ZWL {expenses.get('operational_costs', 0):>15,.2f}
  Loan Loss Provision:       ZWL {expenses.get('loan_loss_provision', 0):>15,.2f}
  Total Expenses:            ZWL {expenses.get('total_expenses', 0):>15,.2f}

PROFITABILITY:
  Gross Profit:              ZWL {profit.get('gross_profit', 0):>15,.2f}
  Net Profit:                ZWL {profit.get('net_profit', 0):>15,.2f}
  Profit Margin:             {profit.get('profit_margin', 0):>18.2f}%

{'-'*80}
KEY RATIOS
{'-'*80}

ROI:                         {report.get('key_ratios', {}).get('roi', 0):.2f}%
Asset Efficiency:            {report.get('key_ratios', {}).get('asset_efficiency', 0):.2f}%
Loan Loss Ratio:             {report.get('key_ratios', {}).get('loan_loss_ratio', 0):.2f}%

{'='*80}
"""
        return content
    
    def _format_par_report(self, report: dict) -> str:
        """Format PAR report as text."""
        metrics = report.get('portfolio_metrics', {})
        
        content = f"""
{'='*80}
ZIMBABWE MICROLENDING SOLUTIONS - PAR ANALYSIS REPORT
{'='*80}

Generated: {report.get('generated_at', 'N/A')}
Report Date: {report.get('report_date', 'N/A')}

{'-'*80}
PORTFOLIO SUMMARY
{'-'*80}

Total Portfolio:             ZWL {metrics.get('total_portfolio', 0):>15,.2f}
Total At Risk:               ZWL {metrics.get('par_30_total', {}).get('amount', 0):>15,.2f}
PAR Ratio:                   {metrics.get('par_30_total', {}).get('ratio', 0):>18.2f}%

{'-'*80}
PAR BREAKDOWN
{'-'*80}

PAR 1-29 Days:
  Amount:                    ZWL {metrics.get('par_1_29', {}).get('amount', 0):>15,.2f}
  Count:                     {metrics.get('par_1_29', {}).get('count', 0):>20} loans
  Ratio:                     {metrics.get('par_1_29', {}).get('ratio', 0):>18.2f}%

PAR 30-59 Days:
  Amount:                    ZWL {metrics.get('par_30_59', {}).get('amount', 0):>15,.2f}
  Count:                     {metrics.get('par_30_59', {}).get('count', 0):>20} loans
  Ratio:                     {metrics.get('par_30_59', {}).get('ratio', 0):>18.2f}%

PAR 60-89 Days:
  Amount:                    ZWL {metrics.get('par_60_89', {}).get('amount', 0):>15,.2f}
  Count:                     {metrics.get('par_60_89', {}).get('count', 0):>20} loans
  Ratio:                     {metrics.get('par_60_89', {}).get('ratio', 0):>18.2f}%

PAR 90+ Days:
  Amount:                    ZWL {metrics.get('par_90_plus', {}).get('amount', 0):>15,.2f}
  Count:                     {metrics.get('par_90_plus', {}).get('count', 0):>20} loans
  Ratio:                     {metrics.get('par_90_plus', {}).get('ratio', 0):>18.2f}%

{'-'*80}
RISK ASSESSMENT
{'-'*80}

Overall Risk Level:          {report.get('risk_assessment', {}).get('overall_risk_level', 'N/A').upper()}
PAR 30 Risk:                 {report.get('risk_assessment', {}).get('par_30_risk', 'N/A').upper()}
PAR 90 Risk:                 {report.get('risk_assessment', {}).get('par_90_risk', 'N/A').upper()}

{'-'*80}
RECOMMENDATIONS
{'-'*80}

"""
        for rec in report.get('recommendations', []):
            content += f"\n{rec.get('priority', '').upper()}: {rec.get('action', '')}"
            content += f"\n  Impact: {rec.get('impact', '')}\n"
        
        content += f"""
{'='*80}
"""
        return content
    
    def _format_risk_report(self, report: dict) -> str:
        """Format risk report as text."""
        content = f"""
{'='*80}
ZIMBABWE MICROLENDING SOLUTIONS - RISK REPORT
{'='*80}

Generated: {report.get('generated_at', 'N/A')}

{'-'*80}
CREDIT RISK
{'-'*80}

Default Rate:                {report.get('credit_risk', {}).get('default_rate', 0):.2f}%
Default Loans:               {report.get('credit_risk', {}).get('default_loans_count', 0)} loans
At Risk Loans:               {report.get('credit_risk', {}).get('at_risk_loans', 0)} loans
Credit Risk Assessment:      {report.get('credit_risk', {}).get('credit_risk_assessment', 'N/A').upper()}

{'-'*80}
CONCENTRATION RISK
{'-'*80}

Largest Customer Exposure:   ZWL {report.get('concentration_risk', {}).get('largest_customer_exposure', 0):,.2f}
Concentration Risk Level:    {report.get('concentration_risk', {}).get('concentration_risk_level', 'N/A').upper()}

Top 5 Customer Exposures:
"""
        for customer in report.get('concentration_risk', {}).get('top_5_customers', []):
            content += f"\n  • {customer.get('customer_id')}: ZWL {customer.get('exposure', 0):,.2f}"
        
        content += f"""

{'-'*80}
OPERATIONAL & LIQUIDITY RISK
{'-'*80}

Liquidity Assessment:        {report.get('liquidity_risk', {}).get('liquidity_assessment', 'N/A')}
Operational Risk Level:      {report.get('operational_risk', {}).get('operational_risk_level', 'N/A').upper()}

{'='*80}
"""
        return content
    
    def export_analytics_summary(self, 
                                analytics_data: dict,
                                par_data: dict,
                                financial_data: dict) -> dict:
        """Export comprehensive analytics summary."""
        export_id = str(uuid.uuid4())
        
        summary = f"""
{'='*80}
COMPREHENSIVE ANALYTICS REPORT
Zimbabwe Microlending Solutions
{'='*80}

Generated: {datetime.now().strftime('%d %B %Y, %H:%M:%S')}

SECTION 1: PORTFOLIO OVERVIEW
{'-'*80}
{str(analytics_data.get('portfolio_metrics', {}))}

SECTION 2: PAR ANALYSIS
{'-'*80}
{str(par_data)}

SECTION 3: FINANCIAL METRICS
{'-'*80}
{str(financial_data)}

{'='*80}
END OF REPORT
{'='*80}
"""
        
        export_record = {
            'export_id': export_id,
            'format': 'text',
            'report_type': 'comprehensive_analytics',
            'generated_at': datetime.now().isoformat(),
            'content': summary,
            'filename': f"analytics_summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        }
        
        self.exports[export_id] = export_record
        return export_record
    
    def get_export(self, export_id: str) -> dict:
        """Get export by ID."""
        return self.exports.get(export_id, {'error': 'Export not found'})
