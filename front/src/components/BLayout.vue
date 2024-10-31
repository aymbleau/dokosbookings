<script setup>
import { useBSidebarToggle } from "@/composables/useBSidebarToggle";
const { asRef: showSidebar } = useBSidebarToggle();
</script>

<template>
  <div class="BLayout fixed inset-0 flex overflow-hidden md:bg-gray-50">
    <BLayoutHeader class="BLayout__top" />

    <BLayoutPanel class="BLayout__side flex flex-col p-2 overflow-auto" :class="showSidebar && 'BLayout__side--visible'">
      <nav class="grow flex flex-col gap-2">
        <BSidebarContents />
      </nav>
    </BLayoutPanel>

    <div class="BLayout__spacer"></div>
    <BLayoutPanel class="BLayout__main md:p-2 overflow-auto !pb-[30vh]">
      <slot />
    </BLayoutPanel>
  </div>
</template>

<style>
.BLayout {
  display: grid;
  grid-template-areas: "top top top" "side spacer main";
  grid-template-columns: clamp(180px, 25vw, 250px) 16px 1fr;
  grid-template-rows: 50px 1fr;
}
.BLayout__top {
  grid-area: top;
}
.BLayout__side {
  grid-area: side;
}
.BLayout__main {
  grid-area: main;
}

@media (max-width: 768px) {
  :root {
    --BSidebarToggle--display: block;
  }
  .BLayout__side {
    grid-column: 1 / -1;
    z-index: 2;
    @apply bg-white transition;
  }
  .BLayout__side:not(.BLayout__side--visible) {
    transform: translateX(-100vw);
  }
  .BLayout__main {
    grid-column: 1 / -1;
  }
}


/* .BLayout {
  --theme-background: v-bind("background_color");
  --theme-foreground: v-bind("text_color");
  --theme-primary: v-bind("primary_color");
  { "background_color": "#f8f9fd", "light_color": "#77cba4", "primary_color": "#e99c2e", "sidebar_color": "#e3e3e3", "text_color": "#616060", "button_gradients": 0, "button_rounded_corners": 0, "button_shadows": 0, "dark_color": "Couleur foncée", "font_properties": "wght@400;500;600;700;800", "font_size": "", "google_font": "Mukta" }
} */
</style>
