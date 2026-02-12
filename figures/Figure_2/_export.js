/**
 * Puppeteer script to export the map as PNG and PDF.
 * Called by create_map.py — not intended to be run directly.
 */
const puppeteer = require("puppeteer");
const path = require("path");
const fs = require("fs");

const PORT = process.env.PORT || 8765;
const URL = `http://127.0.0.1:${PORT}`;
const OUT_DIR = __dirname;

(async () => {
  const browser = await puppeteer.launch({ headless: "new" });
  const page = await browser.newPage();
  await page.setViewport({ width: 1600, height: 1200, deviceScaleFactor: 2 });
  await page.goto(URL, { waitUntil: "networkidle0", timeout: 30000 });
  await new Promise((r) => setTimeout(r, 1000));

  const mapEl = await page.$("#map");
  const legendEl = await page.$(".iso-legend");
  const mapBox = await mapEl.boundingBox();
  const legendBox = await legendEl.boundingBox();

  const clipX = Math.min(mapBox.x, legendBox.x);
  const clipY = mapBox.y;
  const clipRight = Math.max(mapBox.x + mapBox.width, legendBox.x + legendBox.width);
  const clipBottom = legendBox.y + legendBox.height;

  // PNG
  const pngPath = path.join(OUT_DIR, "map.png");
  await page.screenshot({
    path: pngPath,
    clip: {
      x: clipX - 10, y: clipY - 10,
      width: clipRight - clipX + 20,
      height: clipBottom - clipY + 20,
    },
    omitBackground: false,
  });
  console.log(`PNG saved: ${pngPath}`);

  // PDF
  const pdfPath = path.join(OUT_DIR, "map.pdf");
  await page.pdf({
    path: pdfPath,
    format: "A3",
    landscape: true,
    printBackground: true,
    margin: { top: "0.5in", bottom: "0.5in", left: "0.5in", right: "0.5in" },
  });
  console.log(`PDF saved: ${pdfPath}`);

  await browser.close();
})();
