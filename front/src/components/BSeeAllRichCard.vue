<script setup lang="ts">
import { BIcon, BRichCard } from "@/dokos-ui";
defineProps<{ to: any }>();
</script>

<template>
  <BRichCard class="grid" compact hide-top :to="to">
    <div
      class="self-center place-self-center p-4 flex gap-1 items-center text-2xl"
    >
      <span>
        <slot> {{ __("See all") }} </slot>
      </span>
      <BIcon name="arrow-right" size="size-[1em]" />
    </div>
  </BRichCard>
</template>
