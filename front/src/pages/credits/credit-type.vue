<script setup lang="ts">
import BHeader from "@/components/BHeader.vue";
import BHeader1 from "@/components/BHeader1.vue";
import BLayout from "@/components/BLayout.vue";
import BLayoutPage from "@/components/BLayoutPage.vue";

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

      <main>Crédits 1</main>
    </BLayoutPage>
  </BLayout>
</template>
