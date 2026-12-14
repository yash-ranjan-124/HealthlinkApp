import { Start } from "./Start";
import { createRoot } from "react-dom/client";
import { Provider, useSelector } from "react-redux";
import { store, check } from "./store";
import { Shell } from "./Shell";
function App() {
  const status = useSelector(
    (state: ReturnType<typeof store.getState>) => state.status,
  );
  return <Shell status={status} retry={() => store.dispatch(check())} />;
}
const start = location.pathname === "/start";
if (!start) store.dispatch(check());
createRoot(document.getElementById("root")!).render(
  <Provider store={store}>{start ? <Start /> : <App />}</Provider>,
);
