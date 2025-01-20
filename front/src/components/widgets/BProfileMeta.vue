<script setup lang="ts">
import { BIcon } from "@/dokos-ui";
import { computed } from "vue";

const props = defineProps<{
  icon?: string;
  label?: string;
  email?: boolean;
  link?: boolean;
  tel?: boolean;
  value?: string;
}>();

const href = computed(() => {
  if (props.email) return `mailto:${props.value}`;
  if (props.tel) return `tel:${props.value}`;
  if (props.link) return props.value;
});
</script>

<template>
  <p class="font-medium text-sm py-0.5">
    <BIcon v-if="icon" class="size-[1em] mr-1" :name="icon" />
    <span class="sr-only" v-if="label">
      {{ label }}
    </span>
    <a :href="href" target="_blank" v-if="href">
      {{ value }}
    </a>
    <span v-else>
      {{ value }}
    </span>
  </p>
</template>
