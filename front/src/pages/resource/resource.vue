<script setup lang="ts">
import BResourceContractPrice from "@/components/BResourceContractPrice.vue";
import BResourcePrice from "@/components/BResourcePrice.vue";
import BResourceService from "@/components/BResourceService.vue";
import BOpenInDeskButton from "@/components/edit/BOpenInDeskButton.vue";
import BXCancelButton from "@/components/edit/BXCancelButton.vue";
import BXEditBoundary from "@/components/edit/BXEditBoundary.vue";
import BXEditButton from "@/components/edit/BXEditButton.vue";
import BXEditInput from "@/components/edit/BXEditInput.vue";
import BXSaveButton from "@/components/edit/BXSaveButton.vue";
import BRequiredBadgeCard from "@/components/BRequiredBadgeCard.vue";
import BResourceSchedule from "@/components/BResourceSchedule.vue";
import BSlideshow from "@/components/BSlideshow.vue";
import BCreationGuideCard from "@/components/BCreationGuideCard.vue";
import { provideEditHandle } from "@/composables/editBoundary";
import { useAutoReloadDocument } from "@/composables/useAutoReload";
import { BAlert, BButton, BHeader, BHeader2, BHeaderActions, BLayout, BLayoutGrid, BLayoutPage, BTextEditor } from "@/dokos-ui";
import { Resource, booking_resource_t } from "@/types";
import { useTitle } from "@vueuse/core";
import { createDocumentResource, createResource } from "frappe-ui";
import { computed, onUnmounted, reactive, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { getSessionUserInfo } from "@/composables/session";
import { usePortalSettings } from "@/composables/settings";

const props = defineProps(["resourceId"]);

const guidesResource = createResource({
  url: "bookings.ui.api.get_guides_for_resource",
  auto: false,
});

const res: Resource<booking_resource_t> = createResource({
  auto: true,
  cache: useRoute().fullPath,
  url: "bookings.ui.api.get_resource",
  params: {
    route: props.resourceId,
  }
});

const userInfo = getSessionUserInfo()

const portalSettings = usePortalSettings();
const guidesEnabled = computed(() => Boolean(portalSettings.value?.enable_creation_guide));
const hasGuides = computed(() => guidesEnabled.value && guidesResource.data?.length > 0);

watch(
  [() => res.data?.name, guidesEnabled],
  ([name, enabled]) => { if (name && enabled) guidesResource.fetch({ resource_name: name }); },
  { immediate: true }
);

const inEditMode = reactive(new Set());
const isEditable = computed(
  () => res.data?.can_write && res.data?.name && [...inEditMode.keys()].length,
);
watch(inEditMode, () => {
  if (!res.data?.can_write) {
    inEditMode.clear();
  }
});
const editable = ref();
const { on, off } = useAutoReloadDocument();
onUnmounted(off);
watch(isEditable, (isEditable) => {
  if (isEditable) {
    editable.value = on(
      createDocumentResource({
        doctype: "Booking Resource",
        name: res.data?.name,
      }),
    );
  }
});
async function setValue(values) {
  await editable.value?.setValue.submit(values);
  inEditMode.clear();
  res.reload();
}

const image = computed(() => res.data?.website_item_data?.website_image);
const slideshowImages = computed(() => res.data?.slideshow_images || []);
const hasVisual = computed(() => slideshowImages.value.length || image.value);
const title = computed(
  () =>
    res.data?.label ||
    res.data?.website_item_data?.web_item_name ||
    res.data?.name,
);
useTitle(title);

const can_be_booked = computed(() => {
  return res.data?.prices?.length && !missing_badges.value.length
})

const owned_badge_names = computed<string[]>(() => userInfo?.data?.badges ?? []);

const missing_badges = computed(() => {
  return (res.data?.badges ?? []).filter(
    (badge) => !owned_badge_names.value.includes(badge.name),
  );
})

function isOwned(badge: { name: string }) {
  return owned_badge_names.value.includes(badge.name);
}

const handle = provideEditHandle({ res, doctype: "Booking Resource" });
</script>

<template>
  <BLayout>
    <BLayoutPage v-if="res.data">
      <template v-if="hasVisual" #intro>
        <BSlideshow
          :images="slideshowImages"
          :fallback-image="image"
          class="md:hidden max-h-[30vh]"
        />
      </template>

      <BHeader :back-to="true" :title="title">
        <template #title-text>
          <BXEditInput fieldname="label" :value="title" :placeholder="__('Title')" />
        </template>
        <BHeaderActions>
          <BOpenInDeskButton :doc="res.data" />
          <BButton
            :to="{ name: 'Book', query: { r: resourceId } }"
            theme="blue"
            variant="soft"
            leading-icon="calendar"
            v-if="can_be_booked"
          >
            {{ __("Book") }}
          </BButton>
        </BHeaderActions>
      </BHeader>

      <section v-if="hasVisual" class="max-md:hidden">
        <BSlideshow
          :images="slideshowImages"
          :fallback-image="image"
          class="rounded max-h-[50vh]"
        />
      </section>

      <BAlert v-if="missing_badges.length" icon="lock" theme="orange">
        {{ __("This resource is protected. Get the required badges below to be able to book it.") }}
      </BAlert>


      <section v-if="res.data?.html_description">
        <BXEditBoundary
          :res="res"
          doctype="Booking Resource"
          :initialValues="{ html_description: res.data?.html_description }"
        >
          <template #default="{ handle }">
            <div class="flex items-center gap-2 mb-3">
              <BHeader2 class="!p-0"> {{ __("Description") }} </BHeader2>
              <BXEditButton />
              <BXCancelButton />
              <BXSaveButton />
            </div>

            <BTextEditor
              v-if="handle.inEditMode"
              v-model="handle.updates.html_description"
              class="p-2 border-2 rounded b-outline"
            />
            <p
              v-else-if="res.data?.html_description"
              class="p-2 border-2 rounded BTextEditor"
              v-html="res.data?.html_description"
            />
          </template>
        </BXEditBoundary>
      </section>

      <section v-if="res.data?.services?.length">
        <BHeader2 class="mb-1">{{ __("Services") }}</BHeader2>
        <BLayoutGrid>
          <BResourceService
            v-for="service in res.data?.services"
            v-bind="service"
          />
        </BLayoutGrid>
      </section>

      <section v-if="res.data?.prices?.length">
        <BHeader2 class="mb-1"> {{ __("Available rates") }} </BHeader2>
        <BLayoutGrid>
          <BResourcePrice
            :to="{ name: 'Book', query: { r: resourceId, u: price.from_uom } }"
            v-for="price in res.data?.prices"
            :price="price"
          />
          <BResourceContractPrice
            :contractType="contractType"
            v-for="contractType in res.data?.contracts"
          />
        </BLayoutGrid>
      </section>

      <section v-else>
        <BAlert icon="info" theme="gray">
          {{ __("This resource is not yet available for booking.") }}
        </BAlert>
      </section>

      <section v-if="res.data?.badges?.length">
        <BHeader2 class="mb-1">{{ __("Required badges") }}</BHeader2>
        <div v-if="missing_badges.length" class="mb-2 text-sm text-gray-700">
          {{ missing_badges.length === 1 ? __("You are missing the following badge to book this resource:") : __("You are missing the following badges to book this resource:") }}
        </div>
        <div v-else class="mb-2 text-sm text-gray-600">
          {{ __("You have all the badges required for this resource.") }}
        </div>
        <div class="flex flex-wrap gap-2">
          <BRequiredBadgeCard
            v-for="badge in res.data.badges"
            :key="badge.name"
            :badge="badge"
            :owned="isOwned(badge)"
          />
        </div>
      </section>


      <BResourceSchedule :schedule="res.data.schedule" />

      <!-- Creation Guides linked to this resource -->
      <section v-if="hasGuides" class="mt-8">
        <div class="flex items-center justify-between mb-4">
          <BHeader2 class="!mb-0">{{ __("Creation Guides") }}</BHeader2>
          <router-link
            :to="{ name: 'CreationGuides', query: { resource: res.data?.name } }"
            class="text-sm text-blue-600 hover:underline"
          >
            {{ __("See all") }}
          </router-link>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
          <BCreationGuideCard
            v-for="guide in guidesResource.data"
            :key="guide.name"
            :guide="guide"
          />
        </div>
      </section>

    </BLayoutPage>
  </BLayout>
</template>
