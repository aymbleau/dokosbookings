<script setup lang="ts">
import BCreditBalance from "@/components/BCreditBalance.vue";
import BCreditTypesGrid from "@/components/BCreditTypesGrid.vue";
import { BHeader, BHeader2, BLayout, BLayoutPage } from "@/dokos-ui"
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader :title="__('Credits')" />

      <main class="space-y-4">
        <section>
          <BHeader2>{{ __("Credit balance") }}</BHeader2>
          <BCreditBalance />
        </section>
        <section>
          <BHeader2>{{ __("Get credits") }}</BHeader2>
          <BCreditTypesGrid :limit="3" />
        </section>
      </main>
    </BLayoutPage>
  </BLayout>
</template>
