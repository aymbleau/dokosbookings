<script setup lang="ts">
import { BButton } from "@/dokos-ui";
import BCheckoutPanel from "@/components/cart/BCheckoutPanel.vue";
import { closeCart, useCartOpen, useCartRailVisible } from "@/composables/useCart";

/**
 * The checkout docked to the right of the page, rather than over it. Renders nothing
 * while closed, which lets BLayout's `auto` aside column collapse to zero and leaves
 * every other page exactly as it was.
 */
const cartOpen = useCartOpen();
const railVisible = useCartRailVisible();
</script>

<template>
  <Transition name="BCartRail">
    <aside
      v-if="railVisible && cartOpen"
      class="BCartRail h-full overflow-hidden border-l border-gray-200 bg-white"
    >
      <!-- Fixed width inside the animating aside: without it the panel is laid out
           against a width that is still growing, and the whole checkout reflows. -->
      <div class="h-full w-[400px]">
        <BCheckoutPanel>
          <template #header-actions>
            <BButton variant="ghost" leading-icon="x" :aria-label="__('Close')" @click="closeCart" />
          </template>
        </BCheckoutPanel>
      </div>
    </aside>
  </Transition>
</template>

<style>
/* The width lives here rather than as a `w-[400px]` utility: Tailwind's class has the
   same specificity and is emitted later, so it would win over the transition states
   and the rail would snap in and out instead of sliding. */
.BCartRail {
  width: 400px;
  transition:
    width 0.25s ease,
    opacity 0.25s ease;
}
.BCartRail-enter-from,
.BCartRail-leave-to {
  width: 0;
  opacity: 0;
}
</style>
