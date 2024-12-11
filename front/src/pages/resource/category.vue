<script setup lang="ts">
import BAlert from "@/components/BAlert.vue";
import BBackButton from "@/components/BBackButton.vue";
import BButton from "@/components/BButton.vue";
import BEditGroup from "@/components/BEditGroup.vue";
import BHeader from "@/components/BHeader.vue";
import BHeader1 from "@/components/BHeader1.vue";
import BHeaderActions from "@/components/BHeaderActions.vue";
import BLayout from "@/components/BLayout.vue";
import BLayoutBasicGrid from "@/components/BLayoutBasicGrid.vue";
import BLayoutPage from "@/components/BLayoutPage.vue";
import BResourceCard from "@/components/BResourceCard.vue";
import BTextEditor from "@/components/BTextEditor.vue";
import {
  makeHandleFromProps,
  provideEditHandle,
  useSetValueResource,
} from "@/composables/editBoundary";
import { permissions_t, Resource, website_item_t } from "@/types";
import { useTitle } from "@vueuse/core";
import {
  createResource,
  Dropdown as FDropdown,
  Badge as FBadge,
  FeatherIcon,
} from "frappe-ui";
import { computed } from "vue";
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
  url: "bookings.ui.get_resource_group",
  params: {
    route: props.categoryId,
  },
});

const title = computed(() => res.data?.website_title || res.data?.name);
useTitle(title);

const handle = provideEditHandle(makeHandleFromProps({ res }));
const _publish = useSetValueResource({ handle });
const publish = () => _publish.set({ show_in_website: true });
const unpublish = () => _publish.set({ show_in_website: false });
</script>

<template>
  <BLayout>
    <BLayoutPage v-if="res.data">
      <BHeader :title="title">
        <template #title>
          <BHeader1 v-if="title">
            <BBackButton :to="{ name: 'Categories' }" class="-ml-2 mr-1" />
            <BEditGroup
              :initial-value="title"
              fieldname="website_title"
              label="Titre du groupe de ressources"
            />
          </BHeader1>
        </template>
        <BHeaderActions>
          <template v-if="res.data._perms">
            <FBadge theme="red" v-if="res.data?.show_in_website == 0">
              Non publié
            </FBadge>
            <FDropdown
              class="!px-0"
              :options="[
                res.data?.show_in_website
                  ? { label: 'Dé-publier', icon: 'globe', onClick: unpublish }
                  : { label: 'Publier', icon: 'globe', onClick: publish },
              ]"
            >
              <template #default="{ open }">
                <BButton theme="primary">
                  Actions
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
        Ce groupe d'article n'est pas publié donc n'est pas accessible.
      </BAlert>

      <BEditGroup
        :initial-value="res.data?.description"
        fieldname="description"
        label="Description"
        title="Modifier la description"
        direction="block"
      >
        <template #value="{ value }">
          <p v-if="value" v-html="value" class="BTextEditor" />
        </template>
        <template #input="{ value, onChange }">
          <BTextEditor
            :model-value="value"
            @update:model-value="onChange"
          />
        </template>
      </BEditGroup>

      <BLayoutBasicGrid class="gap-4 items-stretch">
        <BResourceCard v-for="itm in res.data?.resources" :itm="itm" />
      </BLayoutBasicGrid>
    </BLayoutPage>
  </BLayout>
</template>
