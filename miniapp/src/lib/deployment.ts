function telegramUrl(value: string | undefined): string {
  const username = value?.trim().replace(/^@/, "") ?? "";
  return /^[A-Za-z0-9_]{5,32}$/.test(username) ? `https://t.me/${username}` : "";
}

export const BOT_URL = telegramUrl(import.meta.env.VITE_BOT_USERNAME);
export const SUPPORT_URL = telegramUrl(import.meta.env.VITE_SUPPORT_USERNAME);
