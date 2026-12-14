import { pages, People } from "./people/People";
import { peopleClient } from "./people/client";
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
const page = (
  /^\/provider\/review\/[a-f0-9-]{36}\/draft$/i.test(location.pathname)
    ? "/provider/review/:id/draft"
    : location.pathname
) as keyof typeof pages;
const protectedPage = Object.hasOwn(pages, page);
if (!start && !protectedPage) store.dispatch(check());
createRoot(document.getElementById("root")!).render(
  <Provider store={store}>
    {protectedPage ? (
      <People path={page} api={peopleClient(sessions)} />
    ) : start ? (
      <Account />
    ) : (
      <App />
    )}
  </Provider>,
);
