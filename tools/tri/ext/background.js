// tri: the toolbar button (or Alt+Shift+T) injects the triangle into the page you are on, or hides it.
chrome.action.onClicked.addListener(async (tab) => {
  if (!tab.id) return;
  try {
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["tri.js"] });
  } catch (e) {
    console.warn("tri: cannot run on this page", e);
  }
});
