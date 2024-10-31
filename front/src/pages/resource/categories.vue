<script setup lang="ts">
import { useAutoReload } from "@/composables/useAutoReload";
import { Resource } from "@/types";
import { createResource } from "frappe-ui";
import { strip } from "@/composables/strip";
import { useRoute } from "vue-router";
import { useTitle } from "@vueuse/core";
import { computed } from "vue";

type resource_group_t = { name: string, route: string, image?: string, website_title?: string, n_resources?: number, description?: string }

const res: Resource<resource_group_t[]> = createResource({
  auto: true,
  cache: useRoute().fullPath,
  url: "bookings.ui.list_resource_groups",
});
useAutoReload(res);

const title = computed(() => "Réserver")
useTitle(title)
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader1>
        <BBackButton :to="{ name: 'Home' }" class="mr-2" />
        <span>{{ title }}</span>
      </BHeader1>

      <BLayoutBasicGrid class="gap-4 items-stretch">
        <template v-for="itm in res.data">
          <BRichCard
            class="aspect-[2] md:aspect-[1.2]"
            :title="itm.website_title || itm.name"
            :image="itm.image"
            :to="{name:'Category',params:{categoryId:itm.route}}"
          >
            <template #title>
              {{ itm.website_title || itm.name }}
            </template>

            <template #badges>
              <BRichCardBadge>
                {{ itm.n_resources }} ressources
              </BRichCardBadge>
            </template>

            <div v-if="itm.description" class="p-2 pt-0 text-sm">
              {{ strip(itm.description || "") }}
            </div>
          </BRichCard>
        </template>
      </BLayoutBasicGrid>
    </BLayoutPage>
  </BLayout>
</template>
