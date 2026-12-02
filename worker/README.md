# Action desktop companion

The companion opens the regular Action website in a fresh Chromium session on your computer. Use your Action account there and complete any checks shown by Action. Once Home Assistant verifies access to digital receipts, the companion closes the window and Action setup continues.

1. Save [action_browser.py](action_browser.py) on your computer. Use Python 3.10 or later on a desktop with a graphical session.
2. Install the dependencies once.

   ```sh
   python -m pip install playwright cryptography
   python -m playwright install chromium
   ```

3. In Home Assistant, choose **Sign in on action.com** in Action setup or **Reconfigure**. Keep the dialog open.
4. Run `python action_browser.py` from the directory containing the file. Paste the temporary pairing URL when prompted. Keep the terminal and browser open while signing in.

Home Assistant needs a reachable HTTPS URL for connections from another computer. HTTP on localhost also works when the companion and Home Assistant run on the same computer. The pairing is valid for up to ten minutes.

The Chromium window uses a disposable browser context. Sign-in remains on the official Action website. The companion sends an encrypted, receipt-scoped session only to the Home Assistant URL you enter.
