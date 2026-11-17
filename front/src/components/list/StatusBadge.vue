<script setup lang="ts">
import { Badge, FeatherIcon } from 'frappe-ui';
import { computed } from 'vue';

const STATUSES = {
  Completed: {
    label: __("Completed"),
    theme: "green",
    variant: "solid",
    icon: "check",
  },
  Active: {
    label: __("Active"),
    theme: "green",
    variant: "solid",
    icon: "check",
  },
  Closed: {
    label: __("Closed", null, "Status badge"),
    theme: "green",
    variant: "solid",
    icon: "check",
  },
  Cancelled: {
    label: __("Cancelled"),
    theme: "red",
    variant: "solid",
    icon: "x",
  },
  Expired: {
    label: __("Expired"),
    theme: "gray",
    variant: "solid",
    icon: "x",
  },
  Terminated: {
    label: __("Terminated", null, "Status badge"),
    theme: "gray",
    variant: "solid",
    icon: "x",
  },
  Return: {
    label: __("Return / Credit note"),
    theme: "blue",
    icon: "corner-up-left",
  },
  Unpaid: {
    label: __("Unpaid"),
    theme: "red",
    variant: "solid",
    icon: "file-text",
  },
  "To Pay": {
    label: __("To pay"),
    theme: "red",
    variant: "solid",
    icon: "shopping-cart",
  },
  "To Deliver": {
    label: __("Awaiting delivery"),
    theme: "blue",
    variant: "solid",
    icon: "package",
  },
  "To Deliver and Bill": {
    label: __("Awaiting delivery/billing"),
    theme: "blue",
    variant: "solid",
    icon: "package",
  },
  "To Bill": {
    label: __("Awaiting billing"),
    theme: "blue",
    variant: "solid",
    icon: "file-text",
  },
  Paid: {
    label: __("Paid"),
    theme: "green",
    icon: "check",
  },
  Open: {
    label: __("Open"),
    theme: "blue",
    variant: "solid",
  },
  Ordered: {
    label: __("Ordered"),
    theme: "blue",
    variant: "solid",
  },
  Working: {
    label: __("In progress"),
    icon: "loader",
    theme: "orange"
  },
  Overdue: {
    label: __("Late payment"),
    icon: "clock",
    theme: "orange"
  },
  "Pending Review": {
    label: __("In review"),
    theme: "orange",
    icon: "eye",
  },
  "Resolved": {
    label: __("Resolved"),
    theme: "green",
  },
  "Replied": {
    label: __("You have received a reply"),
    theme: "blue",
  },
  "On Hold": {
    label: __("On hold"),
    theme: "orange",
  },
  "Pending Upload": {
    label: __("Pending upload"),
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
    label: __("Not confirmed"),
    theme: "orange",
  },
  Confirmed: {
    label: __("Confirmed"),
    theme: "green",
  },
  Draft: {
    label: __("Draft"),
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
