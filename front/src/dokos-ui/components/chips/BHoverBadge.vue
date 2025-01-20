<script setup lang="ts">
import { Badge as FBadge } from "frappe-ui";
defineProps<{ label: string }>();
</script>

<template>
  <div class="relative group">
    <slot></slot>
    <div
      aria-hidden="true"
      class="absolute flex items-center justify-start -top-1 h-0 -left-1 w-0 transition-opacity opacity-0 group-hover:opacity-100 pointer-events-none max-lg:hidden"
    >
      <slot name="badge">
        <FBadge variant="solid" class="shadow-lg">
          {{ label }}
        </FBadge>
      </slot>
    </div>
  </div>
</template>
