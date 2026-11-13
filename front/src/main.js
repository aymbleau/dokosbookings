import { createToast } from "@/utils";
import {
  Badge,
  Button,
  Dialog,
  ErrorMessage,
  FeatherIcon,
  FormControl,
  frappeRequest,
  Input,
  resourcesPlugin,
  setConfig,
  TextInput,
  Tooltip,
} from "frappe-ui";
import { createPinia } from "pinia";
import { createApp } from "vue";
import App from "./App.vue";
import "./index.css";
import { router } from "./router";
import { socket } from "./socket";
import { session } from "./composables/session";
import translationPlugin from "./translation";

import { registerDokosUiComponents } from "@/dokos-ui/register";

import { useSelectedCustomer } from "@/composables/useCustomer"

const GLOBAL_COMPONENTS = {
  FBadge: Badge,
  FButton: Button,
  FDialog: Dialog,
  FErrorMessage: ErrorMessage,
  FeatherIcon: FeatherIcon,
  FFormControl: FormControl,
  FInput: Input,
  FTooltip: Tooltip,
  FTextInput: TextInput,
};


let frappeRequestWithHeader = options => {
  let newOptions = options || {};
  newOptions.headers = options.headers || {};

  const customer = useSelectedCustomer().value;
  if (customer) {
    newOptions.headers["X-Webshop-Customer"] = encodeURIComponent(customer);
  }

  return frappeRequest(newOptions);
};

setConfig("resourceFetcher", frappeRequestWithHeader);
setConfig("translatedMessages", window.translatedMessages || {});
setConfig("fallbackErrorHandler", (error) => {
  if (error.exc_type == "PermissionError") {
    router.push("/login")
  }
  console.log(JSON.parse(JSON.stringify(error)))
  createToast({
    title: error.exc_type || "Error",
    text: (error.messages || []).join(", "),
    icon: "alert-triangle",
    iconClasses: "text-red-500",
  });
});

const pinia = createPinia();
const app = createApp(App);

app.use(resourcesPlugin);
app.use(pinia);
app.use(router);
app.use(translationPlugin);

for (const c in GLOBAL_COMPONENTS) {
  app.component(c, GLOBAL_COMPONENTS[c]);
}

registerDokosUiComponents(app)

app.provide("$socket", socket)

app.config.globalProperties.$socket = socket;
app.config.globalProperties.$toast = createToast;
app.config.globalProperties.$session = session;

const PORTAL_PATH = "/bookings-ui";

if (import.meta.env.DEV) {
  // Tear down any service worker left behind by an earlier dev session. Turning the
  // dev PWA off stops new ones being installed but cannot remove the one already in
  // the browser, which would go on serving a stale shell forever.
  //
  // Scoped to this portal: a bench site serves several PWAs from the same origin, and
  // unregistering all of them would take Drive, HR and the built portal down with us.
  // `window.caches` rather than a bare `caches`, which is undeclared — and therefore a
  // ReferenceError, not undefined — on a non-secure origin.
  const isOurs = (url) => new URL(url, location.origin).pathname.startsWith(PORTAL_PATH);
  navigator.serviceWorker
    ?.getRegistrations()
    .then((registrations) =>
      registrations.filter((r) => isOurs(r.scope)).forEach((r) => r.unregister()),
    )
    .catch((error) => console.warn("bookings-ui: service worker cleanup failed", error));
  window.caches
    ?.keys()
    .then((keys) =>
      // Workbox suffixes its cache names with the registration scope.
      keys.filter((key) => key.includes(PORTAL_PATH)).forEach((key) => caches.delete(key)),
    )
    .catch((error) => console.warn("bookings-ui: cache cleanup failed", error));

  frappeRequest({
    url: "/api/method/bookings.www.bookings_ui.index.get_context_for_dev",
  }).then((values) => {
    for (let key in values) {
      window[key] = values[key];
    }
    if (window.translated_messages) {
      try {
        let msgs = typeof window.translated_messages === "string" ? JSON.parse(window.translated_messages) : window.translated_messages;
        setConfig("translatedMessages", msgs);
        window.translatedMessages = msgs;
      } catch(e) {}
    }
    app.mount("#app");
  }).catch((error) => {
    // mount() only ran on the success path, so any boot failure left a blank page with
    // nothing in it to explain itself. The usual cause is the hostname: Frappe picks
    // the site from the Host header, and localhost matches no site, so the request
    // 404s with "localhost does not exist" and the app never starts.
    console.error("bookings-ui: dev boot failed", error);
    const root = document.querySelector("#app");
    if (root) {
      root.style.cssText = "padding:2rem;white-space:pre-wrap;font-family:monospace";
      root.textContent =
        `Le portail n'a pas pu démarrer.\n\n${String(error?.message || error)}\n\n` +
        `Vérifiez que l'URL utilise le nom du site — http://<site>.localhost:8080/bookings-ui/ — ` +
        `et non http://localhost:8080/.`;
    }
  });
} else {
  app.mount("#app");
}
