# Hosting the Tenant Comparison Report

The report is a single self-contained HTML file (`tenant_comparison_report.html`). Here are ways to share it so others can access it.

---

## Quick options (no account)

### 1. **Python local server (same network only)**

Share on your LAN so colleagues can open it by IP:

```bash
cd tenant-comparison
python3 -m http.server 8765
```

Then open **http://\<your-machine-IP\>:8765/tenant_comparison_report.html** from another device on the same network. Replace `\<your-machine-IP\>` with your computer’s IP (e.g. `192.168.1.100`).

---

### 2. **Temporary public URL with ngrok**

Expose your local folder to the internet for a short-lived shareable link:

1. Install [ngrok](https://ngrok.com/) and sign up (free tier is enough).
2. In one terminal, start the server:
   ```bash
   cd tenant-comparison && python3 -m http.server 8765
   ```
3. In another terminal:
   ```bash
   ngrok http 8765
   ```
4. Use the HTTPS URL ngrok shows (e.g. `https://abc123.ngrok.io`) and append `/tenant_comparison_report.html`.

The link stops working when you close ngrok or the Python server.

---

## Persistent hosting (free tiers)

### 3. **GitHub Pages**

Good if the project is (or can be) in a Git repo.

1. Push the repo to GitHub (you can put only the HTML in a branch or in `docs/`).
2. **Settings → Pages** → Source: “Deploy from a branch” → choose branch and folder (e.g. `/docs` or `/ (root)`).
3. The report will be at `https://<username>.github.io/<repo>/tenant_comparison_report.html`.

To use a subfolder (e.g. `docs/`): put `tenant_comparison_report.html` in that folder, push, then set Pages to that folder.

---

### 4. **Netlify (drag-and-drop)**

1. Go to [netlify.com](https://www.netlify.com/) and sign in.
2. Drag the **folder** that contains `tenant_comparison_report.html` onto the Netlify drop zone.
3. Netlify gives you a URL like `https://random-name-123.netlify.app/tenant_comparison_report.html`.

You can re-drag the folder anytime to update the report. No Git required.

---

### 5. **Vercel**

1. Install Vercel CLI: `npm i -g vercel`
2. From the folder that contains the HTML:
   ```bash
   cd tenant-comparison
   vercel
   ```
3. Follow the prompts. Your report will be at the URL Vercel prints (e.g. `https://tenant-comparison-xxx.vercel.app/tenant_comparison_report.html`).

---

## Internal / sensitive data

The report can include tenant names, roles, settings, and feature gates. If it’s confidential:

- Prefer **internal-only** options: local Python server on a shared drive, or an internal web server (e.g. IIS, nginx) that only your team can reach.
- If you use **GitHub Pages / Netlify / Vercel**, use a **private** repo or private project and restrict access (e.g. password, SSO) if the provider supports it.
- Avoid putting sensitive reports on public GitHub Pages without access control.

---

## Summary

| Goal                         | Option              |
|-----------------------------|---------------------|
| Quick share on same network | Python `http.server` |
| Short-lived public link     | ngrok               |
| Free, persistent, no Git    | Netlify drag-and-drop |
| Free, with Git              | GitHub Pages        |
| Internal / confidential    | Internal server or private hosting |
