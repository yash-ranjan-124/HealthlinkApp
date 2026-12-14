import { Start } from "./Start";
import { createRoot } from "react-dom/client";
import { Provider, useSelector } from "react-redux";
import { createStore, check } from "./store";
import { Shell } from "./Shell";
import { checkReadiness, sessions } from "./http";
import { useAccount } from "./useAccount";
const store = createStore(checkReadiness);
function Account() {
  const props = useAccount(sessions);
  return <Start {...props} />;
}
function App() {
  const status = useSelector(
    (state: ReturnType<typeof store.getState>) => state.status,
  );
  return <Shell status={status} retry={() => store.dispatch(check())} />;
}
const start = location.pathname === "/start";
if (!start) store.dispatch(check());
createRoot(document.getElementById("root")!).render(
  <Provider store={store}>{start ? <Account /> : <App />}</Provider>,
);
