<script setup lang="ts">
import { strip } from "@/composables/strip";
import { useAutoReload } from "@/composables/useAutoReload";
import { BHeader, BLayout, BLayoutGrid, BLayoutPage, BRichCard, BRichCardBadge } from "@/dokos-ui";
import { Resource } from "@/types";
import { useTitle } from "@vueuse/core";
import { createResource } from "frappe-ui";
import { computed } from "vue";
import { useRoute } from "vue-router";

type resource_group_t = {
  name: string;
  route: string;
  image?: string;
  website_title?: string;
  n_resources?: number;
  description?: string;
};

const res: Resource<resource_group_t[]> = createResource({
  auto: true,
  cache: useRoute().fullPath,
  url: "bookings.ui.api.list_resource_groups",
});
useAutoReload(res);

const title = computed(() => __("Book"));
useTitle(title);
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader :back-to="{ name: 'Home' }" :title="title" />

      <BLayoutGrid>
        <template v-for="itm in res.data">
          <BRichCard
            class="aspect-[2] md:aspect-[1.2]"
            :title="itm.website_title || itm.name"
            :image="itm.image"
            :to="{ name: 'Category', params: { categoryId: itm.route } }"
          >
            <template #title>
              {{ itm.website_title || itm.name }}
            </template>

            <template #badges>
              <BRichCardBadge>
                {{ __("{0} resources", [itm.n_resources]) }}
              </BRichCardBadge>
            </template>

            <div v-if="itm.description" class="p-2 pt-0 text-sm">
              {{ strip(itm.description || "") }}
            </div>
          </BRichCard>
        </template>
      </BLayoutGrid>
    </BLayoutPage>
  </BLayout>
</template>
