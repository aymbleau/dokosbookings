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
  // Remove the service worker an earlier dev session installed. Scoped to this
  // portal: other PWAs of the site share the origin.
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
      keys.filter((key) => key.includes(PORTAL_PATH)).forEach((key) => window.caches.delete(key)),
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
    // Frappe picks the site from the Host header, so a bare localhost URL 404s here.
    console.error("bookings-ui: dev boot failed", error);
    const root = document.querySelector("#app");
    if (root) {
      root.style.cssText = "padding:2rem;white-space:pre-wrap;font-family:monospace";
      root.textContent =
        `The portal failed to start.\n\n${String(error?.message || error)}\n\n` +
        `Check that the URL uses the site name — http://<site>.localhost:8080/bookings-ui/ — ` +
        `not http://localhost:8080/.`;
    }
  });
} else {
  app.mount("#app");
}
