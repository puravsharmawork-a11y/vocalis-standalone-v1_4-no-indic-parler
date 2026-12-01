# 2. Vocalis: Setup guide for beginners

No coding knowledge needed. Follow the steps in order. If you get stuck, jump to **2.5 Problems**.

## 2.1 Choose your way

* **A. I was given the finished app** (a Setup.exe, a .dmg or an AppImage): use **2.2**. No Python needed.
* **B. I was given the project folder (a .zip) on Windows**: use **2.3**.
* **C. I was given the project folder on Mac or Linux**: use **2.4**.

## 2.2 Way A: the finished app (no Python)

**Windows**
1. Double-click `Vocalis-Setup.exe`.
2. If Windows says "Windows protected your PC", click **More info**, then **Run anyway** (the app is not signed yet).
3. Click Next until it finishes. Tick "Create a desktop icon".
4. Double-click the **Vocalis** icon on the desktop. A window opens.

**Want to make the Setup.exe yourself?** Double-click `make_setup.bat` (needs Python 3.12). The file appears in `installer\Output`.

**Windows, portable zip (if there is no Setup.exe):** unzip `Vocalis-windows-latest-portable.zip`, open the `Vocalis` folder, double-click `Vocalis.exe`.

**Mac**
1. Open the `.dmg` and drag **Vocalis** into **Applications**.
2. The first time, **right-click** Vocalis, choose **Open**, then **Open** again (the app is not signed yet).
3. Use the build that matches your Mac: "arm64" for newer Apple chips, "x86_64" for older Intel Macs.

**Linux**
1. Right-click the `.AppImage` file, open Properties, and allow "Run as program" (or run `chmod +x Vocalis-x86_64.AppImage`).
2. Double-click it.

## 2.3 Way B: Windows, from the project folder

1. **Unzip** the project folder somewhere simple, for example `C:\Vocalis`. (Do not run it from inside the zip.)
2. Install Python: go to https://www.python.org/downloads/ and download **Python 3.12**.
   On the **first installer screen, tick "Add python.exe to PATH"**. Then click Install Now.
3. Open the Vocalis folder and **double-click `setup.bat`**. A black window opens and installs things. It can take 10 to 30 minutes.
4. It asks two questions. Type `Y` and press Enter for both if you want the best results:
   * "Install the natural voices?" is a big download (about 1 to 2 GB). Say **Y**.
   * "Install translation?" lets English text be spoken in Hindi, Bengali and others. Say **Y**.
5. At the end it runs a self-test. You should see `RESULT: PASS`. It also makes a **Vocalis shortcut on your Desktop**.
6. Start the app by double-clicking **`run.bat`** (or the Desktop shortcut).

## 2.4 Way C: Mac or Linux, from the project folder

1. Unzip the folder.
2. Install Python 3.11 or 3.12 from https://www.python.org/downloads/ (Linux: `sudo apt install python3 python3-venv espeak-ng libsndfile1`).
3. Open **Terminal** in the Vocalis folder and type:
   ```
   ./setup.sh
   ```
   Answer `Y` to both questions (see step 4 above).
4. Start the app with:
   ```
   ./run.sh
   ```

## 2.5 Using it: 5 steps

1. Open the **Make audio** tab.
2. Paste your text, or choose a file (Word, PDF, EPUB, text, HTML, or a scanned image).
3. Pick a **voice**. Use **Preview** to hear it first.
4. Pick the **file type**: MP3, WAV, FLAC, OGG, or **LPF** (audiobook package).
5. Click **Make audio**, wait, then **Download**.

Good to know:
* Text longer than **60 minutes** of audio is split into **Part 1, Part 2, Part 3...** automatically.
* Nothing you type or upload is saved. Audio is deleted from memory after 15 minutes, when you click **Clear now**, or when you close the app.
* The **Check an audio file** tab tests any audio file against the quality rules (PASS or FAIL).

## 2.6 Problems

| What you see | What to do |
|---|---|
| "Python was not found" | Install Python again and **tick "Add python.exe to PATH"**, then run `setup.bat` again |
| Setup stops with an error about the internet | Check the internet, run `setup.bat` again. It continues where it stopped |
| Voices sound robotic | The natural voices were not installed. Run `setup.bat` again and answer **Y** |
| English text with a Hindi voice only says numbers | Install translation (answer **Y** in setup), then choose the Hindi voice again |
| First audio takes very long | Normal: the model is loading. The next ones are faster |
| Window does not open, browser opens instead | Fine. Use the browser tab. It only works on your own computer |
| "Windows protected your PC" or Mac "unidentified developer" | The app is not signed yet. Use **Run anyway** / right-click **Open** |
| Scanned PDF gives no text | Install the Tesseract program, then `pip install -r requirements-ocr.txt` |
| A file is rejected | Check the file type (see 2.5) and that it is under 25 MB |

Still stuck? Copy the last 20 lines of the black window and send them to the developer.
