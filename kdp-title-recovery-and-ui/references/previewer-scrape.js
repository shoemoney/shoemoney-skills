// Run with browser_evaluate on the Cyborg Preview page (kdp.amazon.com/preview/kindle/index.html?...).
// Replace TITLE_ID. Stores base64 JPEGs in window._pages; then dump slices with
// browser_evaluate({function: "() => JSON.stringify(window._pages.slice(0,60))", filename: "chunk0.json"}).
async () => {
  await new Promise(r => setTimeout(r, 10000));
  const u = new URL(location.href); const token = u.searchParams.get('token'); const guid = u.searchParams.get('contentGUID');
  const base = 'https://kdp.amazon.com/preview/kindle/editor/';
  const qs = `&device=FIRE_HD&orientation=PORTRAIT&fontIndex=3&w=1000&h=1600&imgFormat=JPEG&imgCQ=HIGH&token=${token}`;
  const get = async x => (await fetch(x, { credentials: 'include' })).json();
  const dops = await get(base + `GSDWCI/DOPS/TITLE_ID?device=FIRE_HD&cGUID=${guid}&alwaysDisplayMobile=false&token=${token}`);
  const acts = dops.DeviceList[0].ContentInformation.BookActionsList;
  const start = acts.find(a => a.ActionType === 'GOTO_COVER') || acts.find(a => a.ActionType === 'GOTO_SRL');
  let pg = await get(base + start.ActionArguments + qs); window._pages = []; let last = -1, n = 0;
  while (pg && pg.Page && n < 1200) {
    n++; const P = pg.Page; window._pages.push(P.Image);
    const next = P.PageActionsList.find(a => a.ActionType === 'NEXT');
    if (!next || P.CurrentLocation === last) break; last = P.CurrentLocation;
    pg = await get(base + next.ActionArguments + qs);
  }
  return { pages: n, max: dops.DeviceList[0].ContentInformation.MaxLocation };
}
