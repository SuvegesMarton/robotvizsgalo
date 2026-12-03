Root Directory Structure
Keeping runtime files at the root level and tracking only the src/ folder with Git prevents local environment files or API keys from ever causing Git merge conflicts during updates.

Root Folder (DocSupportTool/)

.venv/ — Isolated Python virtual environment managed automatically by the installer script.

.env — Local file storing the Gemini API key (never pushed to GitHub).

install_or_update.ps1 — Master setup and GitHub updater script.

startup.ps1 — One-click launcher for end users.

src/ — The cloned GitHub repository containing all application logic and UI assets.

Inside src/ (GitHub Repository)
Separating routing, AI calls, and Word generation into small modules keeps updates clean and easy to maintain:

requirements.txt — Lists the Python dependencies (Flask, the Google GenAI SDK, python-docx, and python-dotenv).

app.py — The main Flask application handling three routes: serving the web page, receiving the uploaded PDF and focus prompt, and returning the generated Word file as a download.

ai_service.py — Encapsulates the Gemini API logic, sending the PDF bytes and prompt to extract all typed/handwritten text and generate the targeted summary.

doc_service.py — Uses python-docx to format the reviewed summary into a clean Word document in memory without leaving temporary files on the user's machine.

templates/index.html — Single-page web interface featuring a drag-and-drop PDF area, a summary focus input box, editable text areas to review the output, and a download button.

static/ — Holds minimal CSS for clean styling and a small JavaScript file to show a loading spinner while the AI processes the PDF and to trigger the file download.

How the Two PowerShell Scripts Work
install_or_update.ps1 (Admin Setup & GitHub Sync)

Prerequisites: Checks whether Python and Git are installed on the Windows machine and silently installs them via Windows Package Manager if missing.

GitHub Integration: On the first run, it clones your repository directly into the src/ directory. On subsequent runs, it fetches the latest commit from GitHub and resets src/ to match the remote branch, guaranteeing a clean update even if local files were accidentally modified.

Environment & Secrets: Creates .venv/ if absent, installs or upgrades packages from src/requirements.txt, prompts once for the Gemini API key to write .env, and places a shortcut to startup.ps1 on the user's Desktop.

startup.ps1 (Daily End-User Launch)

Background Server: Uses the Python executable inside .venv/ to launch src/app.py on a local port (such as localhost:5000) without requiring global environment activation.

Browser Launch: Waits briefly for the local Flask server to respond, then automatically opens the user's default web browser straight to the tool's interface. Closing the terminal window (or closing the app) shuts down the local server cleanly.