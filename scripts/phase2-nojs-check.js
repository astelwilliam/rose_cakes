async (page) => {
  const context = await page.context().browser().newContext({javaScriptEnabled:false, viewport:{width:390,height:844}});
  const nojs = await context.newPage();
  const errors = [];
  nojs.on('pageerror', error => errors.push(error.message));
  nojs.on('response', response => { if (response.status() >= 400) errors.push(`${response.status()} ${response.url()}`); });
  try {
    await nojs.goto('http://127.0.0.1:8001/catalog/');
    await nojs.getByRole('link', {name:'Choose options for Chocolate celebration', exact:true}).click();
    await nojs.getByRole('radio', {name:'0.50 kg · Chocolate Not specified ₹450.00', exact:true}).check();
    await nojs.getByRole('textbox', {name:'Message on the cake (optional)', exact:true}).fill('No JavaScript check');
    await nojs.getByRole('button', {name:'Add to cart', exact:true}).click();
    if (!await nojs.getByRole('heading', {name:'Your cake box', exact:true}).isVisible()) throw new Error('No-JS cart failed');
    if (await nojs.getByRole('textbox', {name:'Cake message', exact:true}).inputValue() !== 'No JavaScript check') throw new Error('No-JS message was lost');
    await nojs.getByRole('link', {name:'Continue to pickup details', exact:true}).click();
    if (!await nojs.getByRole('heading', {name:'Pickup details', exact:true}).isVisible()) throw new Error('No-JS checkout navigation failed');
    await nojs.screenshot({path:'output/playwright/checkout-nojs-390.png', fullPage:true});
    if (errors.length) throw new Error(JSON.stringify(errors));
    return {javascriptDisabled:true, productSelection:'PASS', cart:'PASS', checkoutNavigation:'PASS', failedResources:errors, orderPlaced:false};
  } finally { await context.close(); }
}
