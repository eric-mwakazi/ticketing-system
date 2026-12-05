/**
 * Opens a private file in a new tab. The link has to be fetched first, and
 * browsers block pop-ups opened after waiting, so the tab is opened right
 * away and pointed at the link once we have it.
 */
export async function openInNewTab(getUrl: () => Promise<string>) {
  const tab = window.open("", "_blank");
  try {
    const url = await getUrl();
    if (tab) {
      tab.opener = null; // the file's page must not be able to reach this one
      tab.location.href = url;
    } else {
      window.open(url, "_blank", "noopener,noreferrer");
    }
  } catch (error) {
    tab?.close();
    throw error;
  }
}
