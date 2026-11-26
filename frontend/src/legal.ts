import * as WebBrowser from "expo-web-browser";

export const PRIVACY_URL = "https://tradusi.com/privacy"; // hosted on the TraduSI website
export const TERMS_URL = "https://www.apple.com/legal/internet-services/itunes/dev/stdeula/"; // Apple standard EULA
export const APPLE_SUBSCRIPTIONS_URL = "https://apps.apple.com/account/subscriptions";

export const openLink = (url: string) => { WebBrowser.openBrowserAsync(url).catch(() => {}); };
