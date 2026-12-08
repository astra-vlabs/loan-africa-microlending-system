// ============================================================================
// Printable documents: ELAND loan application form and loan agreement
// Opens a print-ready page in a new tab. Staff can print it or "Save as PDF".
// ============================================================================

// ---- Company details: fill these in and they will appear on every document ----
export const COMPANY = {
  legalName: 'ELAND (Private) Limited',
  tradingName: 'ELAND Finance',
  tagline: 'Your success, Our passion',
  address: '',        // e.g. '12 Example Street, Harare'
  phone: '',          // e.g. '+263 242 000000'
  email: '',          // e.g. 'loans@elandfinance.co.zw'
  registration: '',   // company / licence number
  formCode: 'EL BIN001',
  // Put your logo file in the frontend "public" folder with this name
  logoFile: '/eland-logo.png'
};

// ---- ELAND loan charges (keep in line with the backend) ----
export const LOAN_TERMS = {
  adminFeeRate: 2,          // % of the disbursed amount, added to the loan and repaid in the instalments
  penaltyRateMonthly: 5,    // % per month on each overdue instalment's unpaid amount
  defaultDays: 15           // days overdue before the full balance can be demanded
};

const escapeHtml = (value) =>
  String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');

const v = (value) => escapeHtml(value || '');

const money = (value, currency) =>
  value || value === 0
    ? `${currency || 'USD'} ${Number(value).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
    : '';

const fullName = (c) => `${c?.first_name || ''} ${c?.last_name || ''}`.trim() || c?.name || '';

const todayText = () =>
  new Date().toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });

const companyContact = () =>
  [COMPANY.address, COMPANY.phone, COMPANY.email, COMPANY.registration && `Reg. ${COMPANY.registration}`]
    .filter(Boolean)
    .map(escapeHtml)
    .join(' &nbsp;|&nbsp; ');

// Open the window straight away (inside the click) so pop-up blockers allow it
export const openPrintWindow = () => {
  const win = window.open('', '_blank');
  if (!win) {
    alert('Your browser blocked the print window. Please allow pop-ups for localhost:3000 and try again.');
    return null;
  }
  win.document.write('<p style="font-family:sans-serif;padding:40px">Preparing document...</p>');
  return win;
};

const baseStyles = `
  @page { size: A4; margin: 15mm; }
  * { box-sizing: border-box; }
  body { font-family: Calibri, 'Segoe UI', Arial, sans-serif; font-size: 11pt; color: #111; margin: 0; }
  .page { max-width: 180mm; margin: 0 auto; padding: 10mm 0; }
  .toolbar { position: sticky; top: 0; background: #1e3a8a; color: #fff; padding: 10px 16px;
             display: flex; gap: 10px; align-items: center; justify-content: space-between; }
  .toolbar button { background: #fff; color: #1e3a8a; border: none; padding: 8px 16px;
                    border-radius: 4px; font-weight: 700; cursor: pointer; }
  .header { text-align: center; margin-bottom: 6px; }
  .header img { max-height: 70px; }
  .brand { font-size: 20pt; font-weight: 800; color: #9a6a00; letter-spacing: 1px; }
  .tagline { font-style: italic; color: #555; font-size: 9pt; }
  .contact { font-size: 8.5pt; color: #444; margin-top: 2px; }
  .code { text-align: right; font-weight: 700; }
  h1 { font-size: 12.5pt; margin: 8px 0 4px; text-transform: uppercase; }
  h2 { font-size: 11pt; margin: 14px 0 6px; text-transform: uppercase; }
  p { margin: 4px 0 8px; line-height: 1.45; }
  table.form { width: 100%; border-collapse: collapse; margin-bottom: 0; }
  table.form td { border: 1px solid #000; padding: 5px 7px; vertical-align: top; width: 50%; }
  table.form td.section { font-weight: 700; background: #f2f2f2; }
  table.form .label { font-weight: 400; }
  table.form .value { font-weight: 700; }
  table.data { width: 100%; border-collapse: collapse; font-size: 9.5pt; }
  table.data th, table.data td { border: 1px solid #999; padding: 4px 6px; text-align: right; }
  table.data th:first-child, table.data td:first-child,
  table.data th:nth-child(2), table.data td:nth-child(2) { text-align: left; }
  table.data th { background: #f2f2f2; }
  .sign-row { display: flex; gap: 30px; margin-top: 22px; }
  .sign-row > div { flex: 1; }
  .line { border-bottom: 1px solid #000; height: 28px; }
  .caption { font-size: 9pt; color: #333; }
  .thumb { width: 45mm; height: 25mm; border: 1px solid #2e7d32; }
  ol li { margin-bottom: 6px; line-height: 1.45; }
  .terms td:first-child { width: 45%; }
  .page-break { page-break-before: always; }
  @media print { .toolbar { display: none; } .page { padding: 0; } }
`;

const header = (title) => `
  <div class="header">
    <img src="${window.location.origin}${COMPANY.logoFile}" alt="" onerror="this.style.display='none'">
    <div class="brand">${escapeHtml(COMPANY.tradingName.toUpperCase())}</div>
    <div class="tagline">${escapeHtml(COMPANY.tagline)}</div>
    ${companyContact() ? `<div class="contact">${companyContact()}</div>` : ''}
  </div>
  ${title}
`;

const writeDocument = (win, title, body) => {
  win.document.open();
  win.document.write(`<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>${escapeHtml(title)}</title>
<style>${baseStyles}</style></head>
<body>
  <div class="toolbar">
    <span>${escapeHtml(title)}</span>
    <button onclick="window.print()">Print / Save as PDF</button>
  </div>
  <div class="page">${body}</div>
  <script>window.onload = function () { setTimeout(function () { window.print(); }, 400); };</script>
</body></html>`);
  win.document.close();
};

const row = (label1, value1, label2, value2) => `
  <tr>
    <td><span class="label">${label1}</span> <span class="value">${value1}</span></td>
    ${label2 !== undefined
      ? `<td><span class="label">${label2}</span> <span class="value">${value2}</span></td>`
      : ''}
  </tr>`;

const wideRow = (label, value) => `
  <tr><td colspan="2"><span class="label">${label}</span> <span class="value">${value}</span></td></tr>`;

// ============================================================================
// ELAND LOAN APPLICATION FORM (same layout as the paper form)
// ============================================================================
export const printApplicationForm = (win, loan, customer) => {
  const c = customer || {};
  const status = c.employment_status || '';
  const statusText = ['Permanent', 'Contract', 'Intern']
    .map(s => (s === status ? `<b><u>${s.toUpperCase()}</u></b>` : s.toUpperCase()))
    .join(' / ');

  const body = `
    ${header('')}
    <div class="code">${escapeHtml(COMPANY.formCode)}</div>
    <h1>${escapeHtml(COMPANY.tradingName)} Loan Application Form</h1>
    <p><b>Information on this form will be kept private and confidential and is only between
    ${escapeHtml(COMPANY.tradingName)}, the borrower, and any other parties as rendered eligible by law.</b></p>

    <table class="form">
      <tr><td colspan="2" class="section">PERSONAL DETAILS</td></tr>
      ${row('FULL NAME &amp; SURNAME:', v(fullName(c)), 'NATIONAL IDENTITY NUMBER:', v(c.national_id))}
      ${row('DATE OF BIRTH:', v(c.date_of_birth), 'Mr/Mrs/Miss/Ms:', v(c.title))}
      ${wideRow('RESIDENTIAL ADDRESS:', v([c.address, c.city, c.country].filter(Boolean).join(', ')))}
      ${row('TELEPHONE NUMBER:', v(c.phone), 'ALTERNATE:', v(c.alternate_phone))}
      ${wideRow('MINISTRY/SECTOR OF EMPLOYMENT:', v(c.employment_sector))}
      ${wideRow('WORK PLACE ADDRESS:', v(c.workplace_address))}
      ${row('OCCUPATION:', v(c.occupation), 'EMPLOYMENT NUMBER:', v(c.employment_number))}
      ${wideRow('EMPLOYMENT STATUS:', statusText)}
      ${row('NET SALARY/ MONTHLY INCOME:', money(c.net_salary, c.salary_currency), 'OTHER INCOME:', money(c.other_income, c.salary_currency))}

      <tr><td colspan="2" class="section">BANKING DETAILS</td></tr>
      ${row('BANK NAME:', v(c.bank_name), 'BRANCH:', v(c.bank_branch))}
      ${wideRow('ACCOUNT NUMBER:', v(c.account_number))}

      <tr><td colspan="2" class="section">LOAN APPLICATION &nbsp;&nbsp;
        <span style="font-weight:400">(Ref: ${v(loan.loan_id)} &nbsp; Date: ${v(loan.application_date)})</span></td></tr>
      ${row('LOAN AMOUNT REQUESTED:', money(loan.amount, loan.currency), 'LOAN TENURE:', `${v(loan.term_months)} months`)}
      ${wideRow('PURPOSE OF LOAN REQUEST:', v(loan.loan_purpose))}
      ${wideRow('TYPE OF SECURITY:', v(loan.collateral_type) + (loan.collateral_value ? ` (value ${money(loan.collateral_value, loan.currency)})` : ''))}

      <tr><td colspan="2">
        <b>DECLARATION</b>
        <p>I do hereby certify that all the information given in this document is true and correct and that
        I have not held back any information that would negatively affect the decision to make the loan.
        I further agree that as a condition of approval of the loan, that loan officers or anyone authorized
        by ${escapeHtml(COMPANY.tradingName)} Directors will be allowed to seek approval from my employer to obtain
        relevant information on the payment and the use of loan funds and any compliance issues with the
        loan agreement.</p>
        <div class="sign-row">
          <div><b>APPLICANT'S SIGNATURE:</b><div class="line"></div>
            <div class="caption">Date: ____________________</div></div>
          <div><b>THUMB PRINT:</b><div class="thumb"></div></div>
        </div>
      </td></tr>

      <tr><td colspan="2">
        <b><u>FOR AND ON BEHALF OF ${escapeHtml(COMPANY.legalName.toUpperCase())}</u></b>
        <div class="sign-row">
          <div>APPROVING OFFICER NAME: <b>${v(loan.approved_by)}</b><div class="line"></div></div>
          <div>SIGNATURE:<div class="line"></div></div>
        </div>
        <div class="sign-row">
          <div>REVIEWED AND VERIFIED BY NAME: <b>${v(loan.reviewed_by)}</b><div class="line"></div></div>
          <div>SIGNATURE:<div class="line"></div></div>
        </div>
      </td></tr>
    </table>
  `;
  writeDocument(win, `Loan Application ${loan.loan_id}`, body);
};

// ============================================================================
// LOAN AGREEMENT (generic template - have it reviewed before real use)
// ============================================================================
export const printLoanAgreement = (win, loan, customer, schedule = []) => {
  const c = customer || {};
  const monthly = loan.monthly_payment;
  // The loan's own terms (copied from its product), falling back to the standard terms
  const terms = {
    adminFeeRate: loan.admin_fee_percent ?? LOAN_TERMS.adminFeeRate,
    penaltyRateMonthly: loan.penalty_rate ?? LOAN_TERMS.penaltyRateMonthly,
    defaultDays: loan.default_days ?? LOAN_TERMS.defaultDays,
    graceDays: loan.penalty_grace_days || 0
  };
  const adminFee = loan.admin_fee || (Number(loan.amount) * terms.adminFeeRate) / 100;
  const financed = loan.amount_financed ?? Number(loan.amount) + adminFee;
  const firstDue = schedule[0]?.due_date || loan.next_payment_due || '';
  const lastDue = schedule[schedule.length - 1]?.due_date || loan.maturity_date || '';

  const scheduleRows = schedule.map(r => `
    <tr>
      <td>${r.payment_number}</td>
      <td>${v(r.due_date)}</td>
      <td>${money(r.principal, loan.currency)}</td>
      <td>${money(r.interest, loan.currency)}</td>
      <td><b>${money(r.total, loan.currency)}</b></td>
      <td>${money(r.balance, loan.currency)}</td>
    </tr>`).join('');

  const body = `
    ${header('')}
    <h1 style="text-align:center">Loan Agreement</h1>
    <p style="text-align:center">Agreement No. <b>${v(loan.loan_id)}</b> &nbsp;|&nbsp; Printed ${todayText()}</p>

    <h2>1. Parties</h2>
    <p><b>The Lender:</b> ${escapeHtml(COMPANY.legalName)}, trading as ${escapeHtml(COMPANY.tradingName)}
      ${COMPANY.address ? `, of ${escapeHtml(COMPANY.address)}` : ''} ("the Lender").</p>
    <p><b>The Borrower:</b> ${v(c.title)} ${v(fullName(c))}, National ID No. <b>${v(c.national_id)}</b>,
      of ${v([c.address, c.city].filter(Boolean).join(', '))}, employed by ${v(c.employment_sector)}
      as ${v(c.occupation)} (Employment No. ${v(c.employment_number)}) ("the Borrower").</p>

    <h2>2. Loan Details</h2>
    <table class="form terms">
      ${row('Principal amount:', money(loan.amount, loan.currency), 'Interest rate:', `${v(loan.interest_rate)}% per annum (reducing balance)`)}
      ${row('Loan tenure:', `${v(loan.term_months)} months`, 'Monthly instalment:', money(monthly, loan.currency))}
      ${row('Total interest:', money(loan.total_interest, loan.currency), 'Total amount repayable:', money(loan.total_repayment, loan.currency))}
      ${row(`Admin fee (${terms.adminFeeRate}% of amount disbursed):`, `${money(adminFee, loan.currency)} (added to loan)`,
        'Amount financed (principal + fee):', money(financed, loan.currency))}
      ${row('Penalty interest on arrears:', `${terms.penaltyRateMonthly}% per month on the overdue instalment amount`,
        'Default period:', `${terms.defaultDays} days overdue`)}
      ${row('Disbursement date:', v(loan.disbursement_date) || 'On disbursement', 'Disbursed via:',
        v([loan.disbursement_method, loan.disbursement_reference].filter(Boolean).join(' - ')) || 'To be confirmed')}
      ${row('First instalment due:', v(firstDue) || 'One month after disbursement', 'Final instalment due:', v(lastDue) || '—')}
      ${wideRow('Purpose of loan:', v(loan.loan_purpose))}
      ${wideRow('Security:', v(loan.collateral_type) + (loan.collateral_value ? ` (value ${money(loan.collateral_value, loan.currency)})` : ''))}
      ${wideRow('Borrower bank account:', v([c.bank_name, c.bank_branch, c.account_number].filter(Boolean).join(', ')))}
    </table>

    <h2>3. Terms and Conditions</h2>
    <ol>
      <li><b>Disbursement and admin fee.</b> The Lender will pay the full principal amount of ${money(loan.amount, loan.currency)}
        to the Borrower by the method stated above once this agreement has been signed by both parties. An
        administration fee of ${terms.adminFeeRate}% of the amount disbursed (${money(adminFee, loan.currency)}) is payable by
        the Borrower. The fee is added to the loan, so the amount financed is ${money(financed, loan.currency)}, and interest is
        charged on the amount financed. The fee is repaid as part of the monthly instalments and is not
        refundable.</li>
      <li><b>Repayment.</b> The Borrower shall repay the loan in ${v(loan.term_months)} equal monthly instalments of
        ${money(monthly, loan.currency)} on or before each due date shown in the repayment schedule attached to this agreement.</li>
      <li><b>Method of repayment.</b> Instalments shall be paid by ${v(loan.collateral_type)
        && loan.collateral_type.toLowerCase().includes('payroll') ? 'payroll deduction (stop order) through the Borrower\'s employer, or ' : ''}
        bank transfer, mobile money or cash at the Lender's offices. The Borrower remains responsible for any
        instalment not received by the due date.</li>
      <li><b>Early settlement.</b> The Borrower may settle the loan in full at any time by paying the outstanding
        principal plus interest accrued up to the settlement date.</li>
      <li><b>Penalty interest.</b> If any instalment is not paid in full on its due date, penalty interest of
        ${terms.penaltyRateMonthly}% of the unpaid amount of that instalment will be charged for each month
        (or part of a month) that it remains overdue, starting ${terms.graceDays ? `${terms.graceDays} days` : 'the day'} after the due date. Penalty interest
        is not charged on instalments that are not yet due. The Borrower shall also pay reasonable costs incurred by the Lender in
        collecting overdue amounts, and the arrears will be recorded against the Borrower.</li>
      <li><b>Default.</b> If the Borrower fails to pay any instalment within ${terms.defaultDays} days of its
        due date, or gives false information, the Borrower will be in default. The full outstanding balance,
        together with accrued interest and penalty interest, shall then become immediately due and payable, and
        the Lender may enforce the security stated above.</li>
      <li><b>Employer consent.</b> In accordance with the declaration signed on the application form, the Borrower
        authorises the Lender to obtain information from the Borrower's employer about salary payments and the
        use of loan funds.</li>
      <li><b>Change of details.</b> The Borrower shall inform the Lender immediately of any change of address,
        telephone number, employer or bank account.</li>
      <li><b>Credit information.</b> The Borrower consents to the Lender sharing repayment information with
        registered credit reference bureaus.</li>
      <li><b>Entire agreement.</b> This agreement, the signed application form and the repayment schedule form the
        whole agreement between the parties. Any change must be in writing and signed by both parties.</li>
      <li><b>Governing law.</b> This agreement is governed by the laws of Zimbabwe.</li>
    </ol>

    <h2>4. Acknowledgement</h2>
    <p>The Borrower confirms that the terms of this agreement, including the interest rate, total amount repayable
      administration fee, penalty interest, default period and repayment schedule, have been explained and are understood, and that a copy of this agreement has been
      received.</p>

    <div class="sign-row">
      <div><b>BORROWER</b><div class="line"></div>
        <div class="caption">Signature &nbsp;&nbsp; Name: ${v(fullName(c))} &nbsp;&nbsp; Date: ________</div></div>
      <div><b>WITNESS</b><div class="line"></div>
        <div class="caption">Signature &nbsp;&nbsp; Name: ______________ &nbsp;&nbsp; Date: ________</div></div>
    </div>
    <div class="sign-row">
      <div><b>FOR AND ON BEHALF OF ${escapeHtml(COMPANY.legalName.toUpperCase())}</b><div class="line"></div>
        <div class="caption">Signature &nbsp;&nbsp; Name: ${v(loan.approved_by) || '______________'} &nbsp;&nbsp; Date: ________</div></div>
      <div><b>WITNESS</b><div class="line"></div>
        <div class="caption">Signature &nbsp;&nbsp; Name: ______________ &nbsp;&nbsp; Date: ________</div></div>
    </div>

    <div class="page-break"></div>
    <h2>Annexure A: Repayment Schedule (${v(loan.loan_id)})</h2>
    ${schedule.length ? `
      <table class="data">
        <thead><tr><th>#</th><th>Due Date</th><th>Principal</th><th>Interest</th><th>Instalment</th><th>Balance</th></tr></thead>
        <tbody>${scheduleRows}</tbody>
      </table>`
      : `<p>The detailed repayment schedule will be issued on disbursement. Monthly instalment:
         <b>${money(monthly, loan.currency)}</b> for ${v(loan.term_months)} months.</p>`}
    <div class="sign-row">
      <div>Borrower's initials:<div class="line"></div></div>
      <div>Lender's initials:<div class="line"></div></div>
    </div>
  `;
  writeDocument(win, `Loan Agreement ${loan.loan_id}`, body);
};


// ============================================================================
// PAYMENT RECEIPT (customer copy + office copy on one page)
// ============================================================================
const receiptCopy = (p, label) => {
  const reversed = p.status === 'reversed';
  return `
    <div class="receipt ${reversed ? 'reversed' : ''}">
      ${reversed ? '<div class="stamp">REVERSED</div>' : ''}
      <div class="receipt-top">
        <div>
          <div class="brand" style="font-size:15pt">${escapeHtml(COMPANY.tradingName.toUpperCase())}</div>
          <div class="tagline">${escapeHtml(COMPANY.tagline)}</div>
          ${p.branch_name
            ? `<div class="contact"><b>${v(p.branch_name)} Branch</b>${p.branch_address ? ` · ${v(p.branch_address)}` : ''}${p.branch_phone ? ` · ${v(p.branch_phone)}` : ''}</div>`
            : (companyContact() ? `<div class="contact">${companyContact()}</div>` : '')}
        </div>
        <div style="text-align:right">
          <div style="font-weight:800;font-size:13pt">PAYMENT RECEIPT</div>
          <div>No. <b>${v(p.receipt_number)}</b></div>
          <div class="caption">${escapeHtml(label)}</div>
        </div>
      </div>

      <table class="form">
        ${row('Received from:', v(p.customer_name)
            + (p.paid_by && p.paid_by.replace(/^(Mr|Mrs|Miss|Ms) /, '') !== p.customer_name
              ? `<br><span class="label">Paid by:</span> ${v(p.paid_by)}` : ''),
          'Date paid:', v(p.payment_date))}
        ${row('Loan number:', v(p.loan_id), 'Customer ID:', v(p.customer_id))}
        ${row('Amount received:', `<span style="font-size:13pt">${money(p.received_amount ?? p.amount, p.received_currency || p.currency)}</span>`
            + (p.converted ? `<br><span class="label">= ${money(p.amount, p.currency)} applied to the loan at ${v(p.exchange_rate)} ZiG per USD</span>` : ''),
          'Payment method:', v(p.method)
            + (p.bank_name ? `<br><span class="label">Bank:</span> ${v(p.bank_name)}` : '')
            + (p.bank_account ? `<br><span class="label">Account:</span> ${v(p.bank_account)}` : '')
            + (p.cheque_number ? `<br><span class="label">Cheque No:</span> ${v(p.cheque_number)}` : '')
            + (p.employer_name ? `<br><span class="label">Employer:</span> ${v(p.employer_name)}` : '')
            + (p.employment_number ? `<br><span class="label">Employment No:</span> ${v(p.employment_number)}` : '')
            + (p.phone_number ? `<br><span class="label">From:</span> ${v(p.phone_number)}` : '')
            + (p.reference ? `<br><span class="label">Ref:</span> ${v(p.reference)}` : ''))}
        <tr><td colspan="2">
          <b>Applied to:</b>
          ${p.penalty_paid ? ` Penalty interest ${money(p.penalty_paid, p.currency)} &nbsp;|` : ''}
          Interest ${money(p.interest_paid, p.currency)} &nbsp;|&nbsp; Principal ${money(p.principal_paid, p.currency)}
          ${p.instalments?.length ? `<br><span class="label">Instalment(s):</span> ${p.instalments.map(n => `#${n}`).join(', ')}` : ''}
          ${p.is_settlement ? `<br><b>Early settlement</b>: unearned interest of ${money(p.interest_waived, p.currency)} waived.` : ''}
        </td></tr>
        ${row('Balance before payment:', money(p.balance_before, p.currency), 'Balance after payment:',
          `<span style="font-size:12pt">${money(p.balance_after, p.currency)}</span>${p.balance_after === 0 ? ' <b>(LOAN FULLY PAID)</b>' : ''}`)}
        ${p.notes ? wideRow('Notes:', v(p.notes)) : ''}
        ${reversed ? wideRow('Reversed:', `${v(p.reversed_at?.slice(0, 10))} by ${v(p.reversed_by)}: ${v(p.reversal_reason)}`) : ''}
      </table>

      <div class="sign-row" style="margin-top:14px">
        <div>Received by: <b>${v(p.received_by)}</b><div class="line"></div><div class="caption">Signature</div></div>
        <div>Customer:<div class="line"></div><div class="caption">Signature</div></div>
      </div>
    </div>`;
};

const RECEIPT_STYLES = `
    <style>
      .receipt { position: relative; border: 1px solid #000; padding: 10px 12px; }
      .receipt-top { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 8px; }
      .cut { border-top: 1px dashed #666; margin: 14px 0; text-align: center; font-size: 8pt; color: #666; }
      .cut span { background: #fff; padding: 0 8px; position: relative; top: -8px; }
      .stamp { position: absolute; top: 40%; left: 25%; transform: rotate(-18deg); font-size: 40pt; font-weight: 800;
               color: rgba(220, 38, 38, 0.35); border: 5px solid rgba(220, 38, 38, 0.35); padding: 4px 18px; }
      .receipt-page + .receipt-page { page-break-before: always; margin-top: 30px; }
    </style>`;

const receiptPage = (p) => `
    <div class="receipt-page">
      ${receiptCopy(p, 'Customer copy')}
      <div class="cut"><span>✂ cut here</span></div>
      ${receiptCopy(p, 'Office copy')}
    </div>`;

export const printReceipt = (win, payment) => {
  const p = payment || {};
  writeDocument(win, `Receipt ${p.receipt_number}`, RECEIPT_STYLES + receiptPage(p));
};

// Several receipts, one per page (e.g. after a bulk import)
export const printReceipts = (win, payments) => {
  const list = payments || [];
  writeDocument(win, `${list.length} Receipts`, RECEIPT_STYLES + list.map(receiptPage).join(''));
};
