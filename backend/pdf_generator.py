"""
PDF Loan Agreement Generator
Generate professional loan agreement documents
"""

from datetime import datetime
from typing import Dict
import os

# Try to import reportlab, if not available use simple text-based PDF
try:
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
    from reportlab.lib import colors
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

class PDFLoanAgreement:
    """Generate professional loan agreement PDFs."""
    
    def __init__(self):
        self.page_size = letter
    
    def generate_agreement(self, 
                          loan_data: Dict,
                          customer_data: Dict,
                          amortization_data: Dict,
                          output_path: str = None) -> str:
        """
        Generate loan agreement PDF.
        
        Args:
            loan_data: Loan details (amount, rate, term, etc.)
            customer_data: Customer information
            amortization_data: Payment schedule
            output_path: Where to save PDF
        
        Returns:
            Path to generated PDF
        """
        
        if not output_path:
            output_path = f"/tmp/loan_agreement_{loan_data.get('loan_id', 'draft')}.pdf"
        
        if REPORTLAB_AVAILABLE:
            return self._generate_pdf_reportlab(loan_data, customer_data, amortization_data, output_path)
        else:
            return self._generate_text_agreement(loan_data, customer_data, amortization_data, output_path)
    
    def _generate_pdf_reportlab(self, loan_data, customer_data, amortization_data, output_path):
        """Generate PDF using reportlab."""
        
        doc = SimpleDocTemplate(output_path, pagesize=self.page_size)
        elements = []
        styles = getSampleStyleSheet()
        
        # Custom styles
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=18,
            textColor=colors.HexColor('#1f4788'),
            spaceAfter=30,
            alignment=1  # Center
        )
        
        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontSize=12,
            textColor=colors.HexColor('#1f4788'),
            spaceAfter=12,
            spaceBefore=12
        )
        
        # Title
        elements.append(Paragraph("LOAN AGREEMENT", title_style))
        elements.append(Spacer(1, 0.3*inch))
        
        # Loan Details
        elements.append(Paragraph("LOAN DETAILS", heading_style))
        loan_summary = self._build_loan_summary_table(loan_data, customer_data)
        elements.append(loan_summary)
        elements.append(Spacer(1, 0.2*inch))
        
        # Terms and Conditions
        elements.append(Paragraph("TERMS AND CONDITIONS", heading_style))
        terms_text = self._get_terms_text(loan_data)
        for para in terms_text:
            elements.append(Paragraph(para, styles['Normal']))
            elements.append(Spacer(1, 0.1*inch))
        
        elements.append(Spacer(1, 0.3*inch))
        
        # Amortization Schedule
        elements.append(PageBreak())
        elements.append(Paragraph("AMORTIZATION SCHEDULE", heading_style))
        schedule_table = self._build_schedule_table(amortization_data)
        elements.append(schedule_table)
        
        # Sign-off
        elements.append(Spacer(1, 0.3*inch))
        elements.append(Paragraph("SIGNATURES", heading_style))
        
        sig_data = [
            ['Borrower', '_' * 30, datetime.now().strftime('%Y-%m-%d')],
            ['Lender', '_' * 30, datetime.now().strftime('%Y-%m-%d')]
        ]
        sig_table = Table(sig_data, colWidths=[1.5*inch, 2*inch, 1*inch])
        sig_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
        ]))
        elements.append(sig_table)
        
        # Build PDF
        doc.build(elements)
        return output_path
    
    def _generate_text_agreement(self, loan_data, customer_data, amortization_data, output_path):
        """Generate text-based agreement (fallback)."""
        
        text = self._get_text_agreement(loan_data, customer_data, amortization_data)
        
        with open(output_path, 'w') as f:
            f.write(text)
        
        return output_path
    
    def _build_loan_summary_table(self, loan_data, customer_data):
        """Build loan summary table."""
        
        data = [
            ['Field', 'Value'],
            ['Borrower Name', f"{customer_data.get('first_name')} {customer_data.get('last_name')}"],
            ['Borrower ID', customer_data.get('id_number', 'N/A')],
            ['Email', customer_data.get('email', 'N/A')],
            ['Phone', customer_data.get('phone_number', 'N/A')],
            ['', ''],
            ['Loan Amount', f"ZWL {loan_data.get('principal', 0):,.2f}"],
            ['Interest Rate', f"{loan_data.get('annual_rate', 0)}% p.a."],
            ['Loan Term', f"{loan_data.get('loan_term_months', 0)} months"],
            ['Monthly Payment', f"ZWL {loan_data.get('monthly_payment', 0):,.2f}"],
            ['Total Interest', f"ZWL {loan_data.get('total_interest', 0):,.2f}"],
            ['Total to Repay', f"ZWL {loan_data.get('total_paid', 0):,.2f}"],
            ['Disbursement Date', loan_data.get('disbursement_date', 'N/A')],
            ['First Payment Due', loan_data.get('first_payment_date', 'N/A')],
        ]
        
        table = Table(data, colWidths=[2.5*inch, 3.5*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1f4788')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 11),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f0f0f0')]),
        ]))
        
        return table
    
    def _build_schedule_table(self, amortization_data):
        """Build amortization schedule table."""
        
        schedule = amortization_data.get('schedule', [])
        
        # Header
        data = [['Payment', 'Date', 'Payment', 'Principal', 'Interest', 'Balance']]
        
        # Add first 24 payments (2 years)
        for payment in schedule[:24]:
            data.append([
                str(payment['payment_number']),
                payment['payment_date'],
                f"ZWL {payment['payment_amount']:,.0f}",
                f"ZWL {payment['principal']:,.0f}",
                f"ZWL {payment['interest']:,.0f}",
                f"ZWL {payment['remaining_balance']:,.0f}"
            ])
        
        if len(schedule) > 24:
            data.append(['...', '...', '...', '...', '...', '...'])
        
        table = Table(data, colWidths=[0.8*inch, 1*inch, 1*inch, 1*inch, 1*inch, 1*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1f4788')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8f8f8')]),
        ]))
        
        return table
    
    def _get_terms_text(self, loan_data):
        """Get terms and conditions text."""
        
        return [
            f"<b>1. LOAN AMOUNT AND REPAYMENT:</b><br/>"
            f"The Lender agrees to lend the Borrower the sum of ZWL {loan_data.get('principal', 0):,.2f} "
            f"(the 'Loan'). The Borrower agrees to repay this amount at an interest rate of "
            f"{loan_data.get('annual_rate', 0)}% per annum over {loan_data.get('loan_term_months', 0)} months.",
            
            f"<b>2. MONTHLY PAYMENT:</b><br/>"
            f"The Borrower's monthly payment is ZWL {loan_data.get('monthly_payment', 0):,.2f}, "
            f"due on the same date each month starting from {loan_data.get('first_payment_date', 'N/A')}.",
            
            "<b>3. LATE PAYMENT:</b><br/>"
            "If a payment is more than 5 days late, a penalty of 1% of the monthly payment will be charged.",
            
            "<b>4. SECURITY:</b><br/>"
            "This loan may be secured by collateral as agreed between the parties.",
            
            "<b>5. DEFAULT:</b><br/>"
            "If the Borrower fails to make three consecutive payments, the Lender may declare "
            "the entire remaining balance immediately due and payable.",
            
            "<b>6. PREPAYMENT:</b><br/>"
            "The Borrower may prepay the loan without penalty.",
            
            "<b>7. GOVERNING LAW:</b><br/>"
            "This agreement is governed by the laws of the Republic of Zimbabwe and the regulations "
            "of the Reserve Bank of Zimbabwe (RBZ).",
        ]
    
    def _get_text_agreement(self, loan_data, customer_data, amortization_data):
        """Get plain text agreement."""
        
        text = f"""
{'='*80}
LOAN AGREEMENT
{'='*80}

BORROWER INFORMATION:
  Name: {customer_data.get('first_name')} {customer_data.get('last_name')}
  ID Number: {customer_data.get('id_number')}
  Email: {customer_data.get('email')}
  Phone: {customer_data.get('phone_number')}

LOAN DETAILS:
  Loan Amount: ZWL {loan_data.get('principal', 0):,.2f}
  Interest Rate: {loan_data.get('annual_rate', 0)}% per annum
  Loan Term: {loan_data.get('loan_term_months', 0)} months
  Monthly Payment: ZWL {loan_data.get('monthly_payment', 0):,.2f}
  Total Interest: ZWL {loan_data.get('total_interest', 0):,.2f}
  Total to Repay: ZWL {loan_data.get('total_paid', 0):,.2f}
  Disbursement Date: {loan_data.get('disbursement_date')}
  First Payment Due: {loan_data.get('first_payment_date')}

TERMS AND CONDITIONS:
1. The Lender agrees to lend the Borrower ZWL {loan_data.get('principal', 0):,.2f}.
2. Interest rate is {loan_data.get('annual_rate', 0)}% per annum.
3. Monthly payment of ZWL {loan_data.get('monthly_payment', 0):,.2f} is due each month.
4. Late payment penalty: 1% of monthly payment (after 5 days).
5. Default occurs after 3 consecutive missed payments.
6. Prepayment is allowed without penalty.
7. This agreement is governed by RBZ regulations and Zimbabwe law.

AMORTIZATION SCHEDULE (First 5 Payments):
{'-'*80}
{'No':<4} {'Date':<12} {'Payment':<15} {'Principal':<15} {'Interest':<15} {'Balance':<15}
{'-'*80}
"""
        
        for payment in amortization_data.get('schedule', [])[:5]:
            text += f"{payment['payment_number']:<4} {payment['payment_date']:<12} "
            text += f"ZWL {payment['payment_amount']:>11,.2f} ZWL {payment['principal']:>11,.2f} "
            text += f"ZWL {payment['interest']:>11,.2f} ZWL {payment['remaining_balance']:>12,.2f}\n"
        
        text += f"""
{'-'*80}

SIGNATURES:

Borrower: ________________________________  Date: {datetime.now().strftime('%Y-%m-%d')}

Lender: ________________________________   Date: {datetime.now().strftime('%Y-%m-%d')}

{'='*80}
"""
        
        return text


def generate_loan_agreement(loan_data: Dict,
                          customer_data: Dict,
                          amortization_data: Dict,
                          output_path: str = None) -> str:
    """Quick function to generate loan agreement."""
    generator = PDFLoanAgreement()
    return generator.generate_agreement(loan_data, customer_data, amortization_data, output_path)


if __name__ == '__main__':
    print("PDF Generator Module - Ready to generate loan agreements")
