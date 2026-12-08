LOAN AFRICA - AI credit decisioning and microlending management
================================================================

Requirements
  Windows 10 or 11 (64-bit) and a web browser. Nothing else needs to be installed:
  the runtime folder contains a private copy of Python and every library the system uses.
  An internet connection is optional (it is only used to load web fonts).

Start
  1. Extract the whole folder somewhere you can write to (for example Documents\LoanAfrica).
  2. Double-click LoanAfrica.bat.
     The first start prepares the database (about 10 seconds); later starts take a few seconds.
  3. Your browser opens Loan Africa at http://localhost:3000.
     On the very first visit, create the Administrator account.

Stop
  Double-click LoanAfrica-Stop.bat, or close the two minimised "Loan Africa" windows.

Other commands (run in this folder)
  LoanAfrica.bat status        what is running
  LoanAfrica.bat demo          load a demo portfolio (140 sample borrowers) so the dashboards have data
  LoanAfrica.bat reset-admin   reset an Administrator password
  LoanAfrica.bat --no-browser  start without opening the browser

Where things are
  config\settings.ini          ports, and whether other computers may connect
  app\instance\                the database (loan_africa.db), secret key and trained AI models: BACK THIS UP
  app\uploads\                 customer documents: BACK THIS UP
  logs\                        api.log, web.log, init.log

Borrower portal
  Borrowers can track an application at http://localhost:3000/track
  (or http://<this PC's address>:3000/track when host = 0.0.0.0 in settings.ini).

Moving to another PC
  Stop Loan Africa, copy the whole folder (including app\instance and app\uploads), and start it there.
