<script setup lang="ts">
import { BHeader, BHeader1, BLayout, BLayoutPage } from "@/dokos-ui";

const props = defineProps<{
  id: string;
}>();
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader>
        <BHeader1>
          <span>{{ id }}</span>
        </BHeader1>
      </BHeader>

      <main>{{ __("Credits") }} 1</main>
    </BLayoutPage>
  </BLayout>
</template>
