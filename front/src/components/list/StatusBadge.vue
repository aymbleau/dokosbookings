<script setup lang="ts">
import { Badge, FeatherIcon } from 'frappe-ui';
import { computed } from 'vue';

const STATUSES = {
  Completed: {
    label: "Terminé",
    theme: "green",
    variant: "solid",
    icon: "check",
  },
  Active: {
    label: "Actif",
    theme: "green",
    variant: "solid",
    icon: "check",
  },
  Closed: {
    label: "Terminé",
    theme: "green",
    variant: "solid",
    icon: "check",
  },
  Cancelled: {
    label: "Annulé",
    theme: "red",
    variant: "solid",
    icon: "x",
  },
  Expired: {
    label: "Expiré",
    theme: "gray",
    variant: "solid",
    icon: "x",
  },
  Terminated: {
    label: "Clôturé",
    theme: "gray",
    variant: "solid",
    icon: "x",
  },
  Return: {
    label: "Retour / Note de crédit",
    theme: "blue",
    icon: "corner-up-left",
  },
  Unpaid: {
    label: "Impayé",
    theme: "red",
    variant: "solid",
    icon: "file-text",
  },
  "To Pay": {
    label: "À payer",
    theme: "red",
    variant: "solid",
    icon: "shopping-cart",
  },
  "To Deliver": {
    label: "En attente de livraison",
    theme: "blue",
    variant: "solid",
    icon: "package",
  },
  "To Deliver and Bill": {
    label: "En attente de livraison/facturation",
    theme: "blue",
    variant: "solid",
    icon: "package",
  },
  "To Bill": {
    label: "En attente de facturation",
    theme: "blue",
    variant: "solid",
    icon: "file-text",
  },
  Paid: {
    label: "Payé",
    theme: "green",
    icon: "check",
  },
  Open: {
    label: "Ouvert",
    theme: "blue",
    variant: "solid",
  },
  Ordered: {
    label: "Commandé",
    theme: "blue",
    variant: "solid",
  },
  Working: {
    label: "En cours",
    icon: "loader",
    theme: "orange"
  },
  Overdue: {
    label: "Retard de paiement",
    icon: "clock",
    theme: "orange"
  },
  "Pending Review": {
    label: "En revue",
    theme: "orange",
    icon: "eye",
  },
  "Resolved": {
    label: "Résolu",
    theme: "green",
  },
  "Replied": {
    label: "Une réponse vous a été apportée",
    theme: "blue",
  },
  "On Hold": {
    label: "En attente",
    theme: "orange",
  },
  "Pending Upload": {
    label: "En attente",
    theme: "orange",
  },
  Missing: {
    label: __("Missing"),
    theme: "orange",
    icon: "alert-circle",
  },
  "Pending Validation": {
    label: __("Pending validation"),
    theme: "orange",
    icon: "clock",
  },
  Rejected: {
    label: __("Rejected"),
    theme: "red",
    variant: "solid",
    icon: "x",
  },
  "Not confirmed": {
    label: "Non confirmé",
    theme: "orange",
  },
  Confirmed: {
    label: "Confirmé",
    theme: "green",
  },
  Draft: {
    label: "Brouillon",
    theme: "orange",
  },
} as const

const props = defineProps<{
  status: keyof typeof STATUSES;
  label?: string;
  icon?: string;
  variant?: string;
  theme?: string;
}>()

const status = computed(() => {
  const fallback = { label: props.status, theme: "gray", variant: "solid", icon: "" }
  const out = { ...fallback, ...STATUSES[props.status] }

  const overrides = { label: props.label, theme: props.theme, variant: props.variant }
  for (const [k, v] of Object.entries(overrides)) {
    if (v) {
      out[k] = v
    }
  }
  return out
})
</script>

<template>
  <Badge :label="status.label" :theme="status.theme" :variant="status.variant as any" class="truncate">
    <template #prefix v-if="status.icon">
      <FeatherIcon :name="status.icon" class="h-3 w-3" aria-hidden="true" />
    </template>
  </Badge>
</template>
