<script setup lang="ts">
import { ref, watchEffect } from "vue";
import { BButton } from "@/dokos-ui";
import BCheckoutPanel from "@/components/cart/BCheckoutPanel.vue";
import { closeCart, useCartOpen } from "@/composables/useCart";
import { useNativeDialog } from "@/composables/useNativeDialog";

/**
 * A native <dialog> rather than a positioned div: it lands in the top layer, so it
 * escapes BLayout's grid and overflow without a teleport, and Escape, the backdrop
 * and the focus trap come with it.
 */
const isOpen = useCartOpen();
const drawer = ref<HTMLDialogElement>();

useNativeDialog(drawer, isOpen);

// The drawer lives in the topbar, on every page. Mounting its contents lazily keeps
// the address lookup off page loads where the customer never opens the cart; once
// opened it stays mounted, so closing animates a filled panel rather than a blank one.
const hasOpened = ref(false);
watchEffect(() => {
  if (isOpen.value) hasOpened.value = true;
});
</script>

<template>
  <dialog
    ref="drawer"
    class="BCartDrawer"
    :aria-label="__('Cart')"
    @close="closeCart"
    @click.self="closeCart"
  >
    <BCheckoutPanel v-if="hasOpened">
      <template #header-actions>
        <BButton variant="ghost" leading-icon="x" :aria-label="__('Close')" @click="closeCart" />
      </template>
    </BCheckoutPanel>
  </dialog>
</template>

<style>
.BCartDrawer {
  margin: 0 0 0 auto;
  height: 100dvh;
  max-height: 100dvh;
  width: min(460px, 100vw);
  max-width: 100vw;
  padding: 0;
  border: 0;
  @apply shadow-2xl;

  translate: 0 0;
  transition:
    translate 0.2s ease,
    overlay 0.2s allow-discrete,
    display 0.2s allow-discrete;
}
.BCartDrawer:not([open]) {
  translate: 100% 0;
}
@starting-style {
  .BCartDrawer[open] {
    translate: 100% 0;
  }
}
.BCartDrawer::backdrop {
  background: rgb(0 0 0 / 0.3);
}
</style>
