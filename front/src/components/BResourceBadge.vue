<script setup lang="ts">

import { Avatar as FAvatar } from "frappe-ui";

defineProps<{
  name?: string;
  image?: string;
}>();
;
</script>

<template>
  <div class="relative p-2 text-black font-medium flex gap-2 self-start items-center">
    <div class="flex items-start">
      <FAvatar
        :shape="'square'"
        :ref_for="true"
        :image="image"
        :label="name"
        size="2xl"
      />
    </div>
    <div class="flex flex-col">
      <div>{{ name }}</div>
    </div>
  </div>
</template>
