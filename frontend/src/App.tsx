import { ChatKitPanel } from "./components/ChatKitPanel";
import { ChatKitList } from "./components/ChatKitList";
import {MyChat} from "./components/ChatKit_resume"

export default function App() {
  return (
    <main className="flex h-screen min-h-screen flex-col items-stretch justify-start bg-slate-100 dark:bg-slate-950">
      <div className="mx-auto flex h-full w-full max-w-5xl flex-col">
        
        <MyChat />

      </div>
      
    </main>
  );
}
