<script setup lang="ts">
import { Avatar as FAvatar } from "frappe-ui";

defineProps<{
  name?: string;
  image?: string;
}>();
</script>

<template>
  <div class="p-2 text-black font-medium flex gap-2 items-center">
    <FAvatar
      shape="square"
      size="2xl"
      :image="image"
      :label="name"
    />
    <div>{{ name }}</div>
  </div>
</template>
