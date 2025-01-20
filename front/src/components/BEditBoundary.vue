<script setup lang="ts">
import {
  makeHandleFromProps,
  provideEditHandle,
} from "@/composables/editBoundary";
import { Resource } from "@/types";

const props = defineProps<{
  doctype?: string;
  name?: string;
  res: Resource;
}>();

const handle = makeHandleFromProps(props);

provideEditHandle(handle);
</script>

<template>
  <slot :handle="handle"></slot>
</template>
