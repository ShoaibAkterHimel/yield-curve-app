# GSOM Yield Curves — Team App (Streamlit)

A shareable web app that reproduces your Colab widget workflow in a clean UI.

## Features
- Load data from **Google Sheets (ID + tab)**, **Google Drive file ID**, **HTTP CSV URL**, or **file upload**.
- **Two-date static comparison** and **animated curve** (Date 1 → Date 2).
- Light/Dark themes, nearest-date fallback, fixed y-axis (0–16%).
- Download the current chart as **self-contained HTML**.

## Quickstart (Streamlit Community Cloud)
1. Create a new app on https://streamlit.io/cloud and connect to a GitHub repo containing these files.
2. Set the app entrypoint to `app.py`.
3. Add `requirements.txt`.
4. Deploy.

## Quickstart (Hugging Face Spaces)
1. Create a new Space (type: **Streamlit**).
2. Upload `app.py` and `requirements.txt`.
3. Hit **Run**.

## Local run
```bash
pip install -r requirements.txt
streamlit run app.py
```
Then open the local URL that appears in the terminal.

## Notes
- For **Google Drive file ID**, the file must be shared with "Anyone with the link".
- For **Google Sheets**, provide the **Sheet ID** and **Tab name**.