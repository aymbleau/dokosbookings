import path from "path";
import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
import frappeui from "frappe-ui/vite";
import Icons from "unplugin-icons/vite";
import Components from "unplugin-vue-components/vite";
import IconsResolver from "unplugin-icons/resolver";
import { FileSystemIconLoader } from "unplugin-icons/loaders";
import { SVG, cleanupSVG, parseColors } from "@iconify/tools";
// import LucideIcons from "./lucide";
import { VitePWA } from "vite-plugin-pwa";

export default defineConfig({
  plugins: [
    frappeui(),
    vue(),
    Components({
      resolvers: IconsResolver({
        prefix: false,
        enabledCollections: ["lucide"],
      }),
    }),
    VitePWA({
      registerType: "autoUpdate",
      // Not in dev: the dev service worker precaches the app shell and then serves it
      // back over the top of vite's HMR, so the browser keeps showing a stale — often
      // blank — portal after every change. See main.js for the matching cleanup.
      devOptions: {
        enabled: false,
      },
      workbox: {
        cleanupOutdatedCaches: true,
      },
      manifest: {
        display: "standalone",
        name: "Dokos Bookings",
        short_name: "Bookings",
        start_url: "/bookings-ui",
        description:
          "Modern, Streamlined, Free and Open Source Customer Service Software",
        /* icons: [
          {
            src: "/assets/bookings/front/manifest/manifest-icon-192.maskable.png",
            sizes: "192x192",
            type: "image/png",
            purpose: "any",
          },
          {
            src: "/assets/bookings/front/manifest/manifest-icon-192.maskable.png",
            sizes: "192x192",
            type: "image/png",
            purpose: "maskable",
          },
          {
            src: "/assets/bookings/front/manifest/manifest-icon-512.maskable.png",
            sizes: "512x512",
            type: "image/png",
            purpose: "any",
          },
          {
            src: "/assets/bookings/front/manifest/manifest-icon-512.maskable.png",
            sizes: "512x512",
            type: "image/png",
            purpose: "maskable",
          },
        ], */
      },
    }),
    Icons({
      compiler: "vue3",
      customCollections: {
        // lucide: LucideIcons,
        espresso: FileSystemIconLoader("./src/assets/icons", async (svg) => {
          const r = new SVG(svg);

          await cleanupSVG(r);
          await parseColors(r, {
            callback: () => "currentColor",
          });

          return r.toMinifiedString();
        }),
        logos: FileSystemIconLoader("./src/assets/logos", async (svg) => {
          const r = new SVG(svg);
          await cleanupSVG(r);
          return r.toMinifiedString();
        }),
      },
    }),
  ],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "src"),
      "@dokos-ui": path.resolve(__dirname, "src", "dokos-ui"),
      "tailwind.config.js": path.resolve(__dirname, "tailwind.config.js"),
    },
  },
  build: {
    outDir: "../bookings/public/bookings-ui",
    emptyOutDir: true,
    target: "es2021",
    sourcemap: true,
    commonjsOptions: {
      include: [/tailwind.config.js/, /node_modules/],
    },
  },
  optimizeDeps: {
    include: ["feather-icons", "showdown", "tailwind.config.js"],
  },
});
