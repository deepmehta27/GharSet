import { cookies, headers } from "next/headers";

import type { Screen } from "./talk";

/** What they picked last time. Without that, Hindi if their phone is in Hindi. */
export async function firstScreen(): Promise<{ screen: Screen; picked: boolean }> {
  const kept = (await cookies()).get("screen")?.value;
  if (kept === "Hindi" || kept === "English") return { screen: kept, picked: true };
  const wanted = (await headers()).get("accept-language") ?? "";
  return { screen: /^hi\b/i.test(wanted) ? "Hindi" : "English", picked: false };
}
