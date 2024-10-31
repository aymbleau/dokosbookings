<script setup lang="ts">
import { Resource, website_item_t } from "@/types";
import { useTitle } from "@vueuse/core";
import { createResource } from "frappe-ui";
import { computed } from "vue";
import { useRoute } from "vue-router";
const props = defineProps(["categoryId"])

const res: Resource<{
  name: string;
  website_title?: string;
  description?: string;
  resources: website_item_t[];
}> = createResource({
  auto: true,
  cache: useRoute().fullPath,
  url: "bookings.ui.get_resource_group",
  params: {
    route: props.categoryId,
  },
});

const title = computed(() => res.data?.website_title || res.data?.name)
useTitle(title)
</script>

<template>
  <BLayout>
    <BLayoutPage v-if="res.data">
      <BHeader1>
        <BBackButton :to="{name:'Categories'}" class="mr-2" />
        <span>Réserver</span>
        <BDecoDot />
        <span>{{ title }}</span>
      </BHeader1>
      <p v-if="res.data?.description" v-html="res.data?.description" />

      <BLayoutBasicGrid class="gap-4 items-stretch">
        <BResourceCard v-for="itm in res.data?.resources" :itm="itm" />
      </BLayoutBasicGrid>
    </BLayoutPage>
  </BLayout>
</template>
