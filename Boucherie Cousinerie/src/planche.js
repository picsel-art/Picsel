// Captures d'images clés : node planche.js <html> <dossier_sortie> t1 t2 ...
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const [html, outDir, ...times] = process.argv.slice(2);
  const browser = await chromium.launch({ args: ['--force-color-profile=srgb', '--allow-file-access-from-files'] });
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  page.on('console', m => console.log('console:', m.text()));
  page.on('pageerror', e => console.log('pageerror:', e.message));
  await page.goto('file://' + path.resolve(html) + '?manual=1');
  await page.waitForFunction(() => window.__ready === true, null, { timeout: 20000 });
  console.log('LOOP', await page.evaluate(() => window.LOOP));
  for (const t of times) {
    await page.evaluate(x => window.renderAt(x), parseFloat(t));
    await page.screenshot({ path: path.join(outDir, 't' + String(t).padStart(5, '0') + '.png') });
  }
  await browser.close();
})();
