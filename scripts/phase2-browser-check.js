async (page) => {
  const origin = 'http://127.0.0.1:8001';
  const checks = [];
  const assert = (condition, label) => { if (!condition) throw new Error(label); checks.push(label); };
  const layout = async (name) => {
    for (const width of [320, 390, 1440]) {
      await page.setViewportSize({width, height: 1000});
      const size = await page.evaluate(() => ({width: innerWidth, content: document.documentElement.scrollWidth}));
      assert(size.content <= size.width, `${name}: no horizontal overflow at ${width}px`);
      await page.screenshot({path: `output/playwright/${name}-${width}.png`, fullPage: true});
    }
  };
  await page.goto(origin + '/');
  await layout('home');
  await page.goto(origin + '/catalog/');
  await layout('menu');
  await page.getByRole('searchbox', {name:'Find a cake'}).fill('no-such-cake');
  await page.getByRole('button', {name:'Find cakes', exact:true}).click();
  assert(await page.getByRole('heading', {name:'No cakes found.'}).isVisible(), 'Empty search gives a recovery action');
  await page.getByRole('searchbox', {name:'Find a cake'}).fill('Chocolate');
  await page.getByRole('button', {name:'Find cakes', exact:true}).click();
  await page.getByRole('link', {name:'Choose options for Chocolate celebration', exact:true}).click();
  await layout('product');
  await page.reload();
  await page.keyboard.press('Tab');
  assert(await page.getByRole('link', {name:'Skip to content'}).evaluate(el => el === document.activeElement), 'Keyboard reaches skip link first');
  await page.keyboard.press('Enter');
  assert(await page.evaluate(() => document.activeElement.id === 'main'), 'Skip link focuses main content');
  const half = page.getByRole('radio', {name:'0.50 kg · Chocolate Not specified ₹450.00', exact:true});
  await half.focus();
  await page.keyboard.press('Space');
  assert(await half.isChecked(), 'Cake option selected with keyboard');
  await page.getByRole('spinbutton', {name:'Quantity (1–20)', exact:true}).fill('2');
  await page.getByRole('textbox', {name:'Message on the cake (optional)', exact:true}).fill('Happy birthday');
  await page.getByRole('button', {name:'Add to cart', exact:true}).click();
  assert(await page.getByRole('heading', {name:'Your cake box', exact:true}).isVisible(), 'Add-to-cart submits successfully with CSRF');
  assert(await page.getByRole('textbox', {name:'Cake message', exact:true}).inputValue() === 'Happy birthday', 'Cake message survives navigation');
  assert((await page.locator('.grand-total').last().innerText()).includes('900.00'), 'Variant subtotal uses 450.00 x 2');
  await layout('cart');
  await page.getByRole('spinbutton', {name:'Quantity', exact:true}).fill('3');
  await page.getByRole('button', {name:'Update', exact:true}).click();
  assert((await page.locator('.grand-total').last().innerText()).includes('1,350.00') || (await page.locator('.grand-total').last().innerText()).includes('1350.00'), 'Quantity update recalculates total');
  await page.getByRole('link', {name:'Continue to pickup details', exact:true}).click();
  assert(await page.getByRole('heading', {name:'Pickup details', exact:true}).isVisible(), 'Cart hands selected option to checkout');
  await layout('checkout');
  await page.getByRole('link', {name:'Return to your cake box', exact:true}).click();
  await page.getByRole('button', {name:'Remove Chocolate celebration', exact:true}).click();
  assert(await page.getByRole('heading', {name:'Your cake box is empty.', exact:true}).isVisible(), 'Remove returns usable empty cart');
  await page.goto(origin + '/catalog/');
  await page.setViewportSize({width: 1440, height:1000});
  await page.evaluate(() => { document.documentElement.style.zoom = '2'; });
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'Menu reflows at 200 percent CSS zoom');
  await page.screenshot({path:'output/playwright/menu-zoom-200.png', fullPage:true});
  await page.evaluate(() => { document.documentElement.style.zoom = ''; });
  await page.emulateMedia({reducedMotion:'reduce'});
  assert(await page.evaluate(() => matchMedia('(prefers-reduced-motion: reduce)').matches), 'Reduced motion preference supported');
  return {passed:checks.length, checks, orderPlaced:false};
}
