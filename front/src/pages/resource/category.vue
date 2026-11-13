<script setup lang="ts">
import BEditGroup from "@/components/BEditGroup.vue";
import BResourceCard from "@/components/BResourceCard.vue";
import BResourceSearch from "@/components/BResourceSearch.vue";
import { filterBySearch } from "@/composables/search";
import {
  makeHandleFromProps,
  provideEditHandle,
  useSetValueResource,
} from "@/composables/editBoundary";
import { BAlert, BButton, BHeader, BHeaderActions, BLayout, BLayoutGrid, BLayoutPage, BTextEditor } from "@/dokos-ui";
import { permissions_t, Resource, RESOURCE_SEARCH_FIELDS, website_item_t } from "@/types";
import { useTitle } from "@vueuse/core";
import {
  createResource,
  Dropdown as FDropdown,
  Badge as FBadge,
  FeatherIcon,
} from "frappe-ui";
import { computed, ref } from "vue";
import { useRoute } from "vue-router";
const props = defineProps(["categoryId"]);

const res: Resource<{
  name: string;
  website_title?: string;
  description?: string;
  resources: website_item_t[];
  show_in_website?: boolean | number;
  _perms?: permissions_t;
}> = createResource({
  auto: true,
  cache: useRoute().fullPath,
  url: "bookings.ui.api.get_resource_group",
  params: {
    route: props.categoryId,
  },
});

const title = computed(() => res.data?.website_title || res.data?.name);
useTitle(title);

const searchQuery = ref("");
const searchedResources = computed(() =>
  filterBySearch(res.data?.resources, searchQuery.value, RESOURCE_SEARCH_FIELDS),
);

const handle = provideEditHandle(makeHandleFromProps({ res }));
const _publish = useSetValueResource({ handle });
const publish = () => _publish.set({ show_in_website: true });
const unpublish = () => _publish.set({ show_in_website: false });
</script>

<template>
  <BLayout>
    <BLayoutPage v-if="res.data">
      <BHeader :title="title" :back-to="{ name: 'Categories' }">
        <template #title-text>
          <BEditGroup
            :initial-value="title"
            fieldname="website_title"
            :label="__('Resource group title')"
          />
        </template>
        <BHeaderActions>
          <template v-if="res.data._perms">
            <FBadge theme="red" v-if="res.data?.show_in_website == 0">
              {{ __("Not published") }}
            </FBadge>
            <FDropdown
              class="!px-0"
              :options="[
                res.data?.show_in_website
                  ? { label: __('Unpublish'), icon: 'globe', onClick: unpublish }
                  : { label: __('Publish'), icon: 'globe', onClick: publish },
              ]"
            >
              <template #default="{ open }">
                <BButton theme="primary">
                  {{ __("Actions") }}
                  <FeatherIcon
                    class="size-4 transition"
                    :class="open && '-rotate-180'"
                    name="chevron-down"
                  />
                </BButton>
              </template>
            </FDropdown>
          </template>
        </BHeaderActions>
      </BHeader>

      <BAlert theme="red" v-if="res.data?.show_in_website == 0">
        {{ __("This item group is not published, so it is not accessible.") }}
      </BAlert>

      <BEditGroup
        :initial-value="res.data?.description"
        fieldname="description"
        :label="__('Description')"
        :title="__('Edit the description')"
        direction="block"
      >
        <template #value="{ value }">
          <p v-if="value" v-html="value" class="BTextEditor" />
        </template>
        <template #input="{ value, onChange }">
          <BTextEditor :model-value="value" @update:model-value="onChange" />
        </template>
      </BEditGroup>

      <BResourceSearch
        v-if="res.data?.resources?.length"
        v-model="searchQuery"
        :result-count="searchedResources.length"
      />
      <BLayoutGrid>
        <BResourceCard v-for="itm in searchedResources" :itm="itm" />
      </BLayoutGrid>
    </BLayoutPage>
  </BLayout>
</template>
