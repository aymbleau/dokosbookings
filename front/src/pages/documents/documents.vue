<script setup lang="ts">
import { BHeader, BLayout, BLayoutPage } from "@/dokos-ui";
import BListOfDocuments from "@/components/list/BListOfDocuments.vue";
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader :title="__('My documents')" />
      <main>
        <BListOfDocuments />
      </main>
    </BLayoutPage>
  </BLayout>
</template>