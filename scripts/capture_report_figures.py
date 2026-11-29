import subprocess
import time
import urllib.request
import json
import asyncio
import websockets
import base64
import os
import shutil

OUTPUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "docs", "images"))
os.makedirs(OUTPUT_DIR, exist_ok=True)

async def send_cdp(ws, method, params=None, msg_id=1):
    req = {"id": msg_id, "method": method, "params": params or {}}
    await ws.send(json.dumps(req))
    while True:
        resp = json.loads(await ws.recv())
        if resp.get("id") == msg_id:
            return resp.get("result", {})

async def capture():
    # Start Chrome headless
    chrome_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    proc = subprocess.Popen([
        chrome_path,
        "--headless=new",
        "--no-sandbox",
        "--disable-gpu",
        "--remote-debugging-port=9222",
        "--window-size=1600,1600",
        "about:blank"
    ])

    try:
        await asyncio.sleep(2)
        # Get target WebSocket URL
        tabs = json.loads(urllib.request.urlopen("http://127.0.0.1:9222/json").read())
        ws_url = tabs[0]["webSocketDebuggerUrl"]
        print(f"Connected to CDP: {ws_url}")

        async with websockets.connect(ws_url, max_size=20*1024*1024) as ws:
            # Enable Page and Runtime
            await send_cdp(ws, "Page.enable", {}, 1)
            await send_cdp(ws, "Runtime.enable", {}, 2)
            await send_cdp(ws, "Emulation.setDeviceMetricsOverride", {
                "width": 1600,
                "height": 1600,
                "deviceScaleFactor": 1,
                "mobile": False
            }, 3)

            # -------------------------------------------------------------
            # FIGURE 3: FastAPI Interactive Documentation (/api/docs)
            # -------------------------------------------------------------
            print("Navigating to /api/docs...")
            await send_cdp(ws, "Page.navigate", {"url": "http://127.0.0.1:8000/api/docs"}, 10)
            await asyncio.sleep(3) # wait for swagger-ui to render

            # Take screenshot of the top viewport of FastAPI docs
            res = await send_cdp(ws, "Page.captureScreenshot", {"format": "png"}, 11)
            img_data = base64.b64decode(res["data"])
            fig3_path = os.path.join(OUTPUT_DIR, "figure3_fastapi_docs.png")
            with open(fig3_path, "wb") as f:
                f.write(img_data)
            print(f"Saved Figure 3: {fig3_path} ({len(img_data)} bytes)")

            # -------------------------------------------------------------
            # NAVIGATE TO OBSERVATORY FRONTEND (http://127.0.0.1:8000/)
            # -------------------------------------------------------------
            print("Navigating to Observatory UI...")
            await send_cdp(ws, "Page.navigate", {"url": "http://127.0.0.1:8000/"}, 20)
            await asyncio.sleep(3) # wait for React to load and fetch health

            # -------------------------------------------------------------
            # FIGURE 4: Experiment Configuration Screen (Section 1)
            # -------------------------------------------------------------
            # Find bounding rect of Section 1
            eval_res = await send_cdp(ws, "Runtime.evaluate", {
                "expression": """
                (() => {
                    const sections = Array.from(document.querySelectorAll('section'));
                    const s1 = sections.find(s => s.innerText.includes('SECTION 1 — EXPERIMENT INPUT'));
                    if (!s1) return null;
                    const r = s1.getBoundingClientRect();
                    return { x: r.x, y: r.y, width: r.width, height: r.height };
                })()
                """,
                "returnByValue": True
            }, 30)

            rect1 = eval_res.get("result", {}).get("value")
            if rect1:
                print(f"Found Section 1 rect: {rect1}")
                # Clip screenshot to Section 1
                res = await send_cdp(ws, "Page.captureScreenshot", {
                    "format": "png",
                    "clip": {
                        "x": max(0, rect1["x"] - 8),
                        "y": max(0, rect1["y"] - 8),
                        "width": rect1["width"] + 16,
                        "height": rect1["height"] + 16,
                        "scale": 1
                    }
                }, 31)
                img_data = base64.b64decode(res["data"])
                fig4_path = os.path.join(OUTPUT_DIR, "figure4_experiment_input.png")
                with open(fig4_path, "wb") as f:
                    f.write(img_data)
                print(f"Saved Figure 4: {fig4_path} ({len(img_data)} bytes)")
            else:
                print("Warning: Section 1 element not found!")

            # -------------------------------------------------------------
            # RUN PIPELINE TO POPULATE LIVE PIPELINE WITH REAL NODES/STATUS
            # -------------------------------------------------------------
            print("Clicking Run Experiment button to populate Live Pipeline...")
            await send_cdp(ws, "Runtime.evaluate", {
                "expression": """
                (() => {
                    const buttons = Array.from(document.querySelectorAll('button'));
                    const runBtn = buttons.find(b => b.innerText.includes('Run Observatory') || b.innerText.includes('Execute Pipeline') || b.innerText.includes('Run Experiment'));
                    if (runBtn) { runBtn.click(); return 'clicked'; }
                    return 'button not found';
                })()
                """
            }, 40)
            # Wait for execution and live animation to complete
            await asyncio.sleep(6)

            # -------------------------------------------------------------
            # FIGURE 5: Live Multi-Agent Pipeline (Section 2)
            # -------------------------------------------------------------
            eval_res2 = await send_cdp(ws, "Runtime.evaluate", {
                "expression": """
                (() => {
                    const sections = Array.from(document.querySelectorAll('section'));
                    const s2 = sections.find(s => s.innerText.includes('SECTION 2 — LIVE PIPELINE'));
                    if (!s2) return null;
                    const r = s2.getBoundingClientRect();
                    return { x: r.x, y: r.y, width: r.width, height: r.height };
                })()
                """,
                "returnByValue": True
            }, 50)

            rect2 = eval_res2.get("result", {}).get("value")
            if rect2:
                print(f"Found Section 2 rect: {rect2}")
                # Scroll element into view if needed
                await send_cdp(ws, "Runtime.evaluate", {
                    "expression": """
                    (() => {
                        const sections = Array.from(document.querySelectorAll('section'));
                        const s2 = sections.find(s => s.innerText.includes('SECTION 2 — LIVE PIPELINE'));
                        if (s2) s2.scrollIntoView();
                    })()
                    """
                }, 51)
                await asyncio.sleep(1)

                # Re-evaluate rect after scroll
                eval_res2_scrolled = await send_cdp(ws, "Runtime.evaluate", {
                    "expression": """
                    (() => {
                        const sections = Array.from(document.querySelectorAll('section'));
                        const s2 = sections.find(s => s.innerText.includes('SECTION 2 — LIVE PIPELINE'));
                        if (!s2) return null;
                        const r = s2.getBoundingClientRect();
                        return { x: r.x, y: r.y, width: r.width, height: r.height };
                    })()
                    """,
                    "returnByValue": True
                }, 52)
                rect2_s = eval_res2_scrolled.get("result", {}).get("value") or rect2

                res = await send_cdp(ws, "Page.captureScreenshot", {
                    "format": "png",
                    "clip": {
                        "x": max(0, rect2_s["x"] - 8),
                        "y": max(0, rect2_s["y"] - 8),
                        "width": rect2_s["width"] + 16,
                        "height": rect2_s["height"] + 16,
                        "scale": 1
                    }
                }, 53)
                img_data = base64.b64decode(res["data"])
                fig5_path = os.path.join(OUTPUT_DIR, "figure5_live_pipeline.png")
                with open(fig5_path, "wb") as f:
                    f.write(img_data)
                print(f"Saved Figure 5: {fig5_path} ({len(img_data)} bytes)")
            else:
                print("Warning: Section 2 element not found!")

    finally:
        proc.terminate()
        print("Chrome terminated.")

if __name__ == "__main__":
    asyncio.run(capture())
