<script setup lang="ts">
import BHeader1 from "./BHeader1.vue";

defineProps<{ title?: string }>();
</script>

<template>
  <header class="flex flex-wrap justify-between gap-2 items-center">
    <div
      class="flex items-center relative"
      v-if="$slots.title || title"
    >
      <slot name="title">
        <BHeader1 v-if="title">
          {{ title }}
        </BHeader1>
      </slot>
      <div
        aria-hidden="true"
        class="absolute w-0 h-0 flex justify-start self-start items-start pointer-events-none text-[24px] md:text-[32px] xl:text-[42px]"
      >
        <div
          class="h-[1em] w-[0.4em] left-[-0.2em] BLayoutPage__negate-padding !mt-0 bg-[var(--theme-primary)] rounded-full absolute"
        />
      </div>
    </div>

    <slot></slot>
  </header>
</template>
