import * as WebBrowser from "expo-web-browser";

export const PRIVACY_URL = `${process.env.EXPO_PUBLIC_BACKEND_URL}/api/privacy-policy`;
export const TERMS_URL = "https://www.apple.com/legal/internet-services/itunes/dev/stdeula/"; // Apple standard EULA
export const APPLE_SUBSCRIPTIONS_URL = "https://apps.apple.com/account/subscriptions";

export const openLink = (url: string) => { WebBrowser.openBrowserAsync(url).catch(() => {}); };
