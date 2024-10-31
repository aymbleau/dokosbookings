<script setup lang="ts">
import { computed, onMounted, watch } from "vue";
import { Toasts } from "frappe-ui";
import { createToast } from "@/utils";
import { withCustomTheme } from "./composables/withCustomTheme";
import { useTheming } from "./composables/useTheming";
import { watchImmediate } from "@vueuse/core";
// import { useConfigStore } from "@/stores/config";

// useConfigStore();

onMounted(async () => {
  window.addEventListener("online", () => {
    createToast({
      title: "You are now online",
      icon: "wifi",
      iconClasses: "stroke-green-600",
    });
  });

  window.addEventListener("offline", () => {
    createToast({
      title: "You are now offline",
      icon: "wifi-off",
      iconClasses: "stroke-red-600",
    });
  });
});

withCustomTheme();
</script>

<template>
  <RouterView class="antialiased" />
  <Toasts />

  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link
    rel="preconnect"
    href="https://fonts.gstatic.com"
    crossorigin="anonymous"
  />
</template>

<style>
.b-outline {
  @apply focus-within:outline outline-2 outline-blue-500 outline-offset-2;
}
</style>
