import { App } from "@/components/App";
import { firstScreen } from "@/lib/firstScreen";

export default async function Page() {
  const { screen, picked } = await firstScreen();
  return <App first={screen} picked={picked} />;
}
