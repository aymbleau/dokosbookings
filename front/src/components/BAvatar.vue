<script setup>
import { Avatar as FAvatar } from "frappe-ui";
const props = defineProps(["image", "label", "size"])
</script>

<template>
  <FAvatar
    :image="image"
    :label="label"
    :size="size"
    shape="square"
  />
</template>
