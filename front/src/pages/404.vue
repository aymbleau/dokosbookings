<script setup lang="ts">
import {
  BHeader,
  BLayoutPage,
  BLayout,
  BIcon,
} from "@/dokos-ui";
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader :title="__('Page not found')" />
      <div class="min-h-[60vh] flex flex-col items-center justify-center gap-4">
        <BIcon name="help-circle" class="size-16 text-primary" />
        <div class="text-[5vmin] font-semibold text-center">
          {{ __("Page not found") }}
        </div>
        <BButton size="xl" theme="primary" :to="{ name: 'Home' }">
          {{ __("Back to home") }}
        </BButton>
      </div>
    </BLayoutPage>
  </BLayout>
</template>
