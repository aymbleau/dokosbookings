<script setup lang="ts">
import { BAlert } from "@/dokos-ui";
import { computed } from "vue";

const STATUSES = {
  Confirmed: {
    label: "Votre réservation a été confirmée !",
    theme: "green",
    variant: "solid",
    icon: "check",
  },
  "Not confirmed": {
    label: "Votre réservation n'a pas été confirmée par les gestionnaires du lieu",
    theme: "gray",
    variant: "subtle",
    icon: "clock",
  },
  "In cart": {
    label: "Votre réservation est dans votre panier. Elle sera confirmée quand vous aurez passé commande.",
    theme: "orange",
    variant: "solid",
    icon: "shopping-cart",
  },
  Cancelled: {
    label: "Votre réservation a été annulée",
    theme: "red",
    variant: "solid",
    icon: "x",
  },
} as const;

const props = defineProps<{
  status: keyof typeof STATUSES;
  label?: string;
  icon?: string;
  variant?: string;
  theme?: string;
}>();

const status = computed(() => {
  const fallback = {
    label: props.status,
    theme: "gray",
    variant: "solid",
    icon: "",
  };
  const out = { ...fallback, ...STATUSES[props.status] };

  const overrides = {
    label: props.label,
    theme: props.theme,
    variant: props.variant,
  };
  for (const [k, v] of Object.entries(overrides)) {
    if (v) {
      out[k] = v;
    }
  }
  return out;
});
</script>

<template>
  <BAlert :icon="status.icon" :theme="status.theme" :variant="status.variant">
    <span>
      {{ status.label }}
    </span>
  </BAlert>
</template>
