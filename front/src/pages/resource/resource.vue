<script setup lang="ts">
import { useAutoReloadDocument } from "@/composables/useAutoReload";
import { Resource, booking_resource_t } from "@/types";
import { useTitle } from "@vueuse/core";
import { createDocumentResource, createResource } from "frappe-ui";
import { computed, onUnmounted, reactive, ref, watch } from "vue";
import { useRoute } from "vue-router";

const props = defineProps(["resourceId"])

const res: Resource<booking_resource_t> = createResource({
  auto: true,
  cache: useRoute().fullPath,
  url: "bookings.ui.get_resource",
  params: {
    route: props.resourceId,
  },
});

const inEditMode = reactive(new Set())
const isEditable = computed(() => res.data?.can_write && res.data?.name && [...inEditMode.keys()].length)
watch(inEditMode, () => {
  if (!res.data?.can_write) {
    inEditMode.clear()
  }
})
const editable = ref();
const { on, off } = useAutoReloadDocument();
onUnmounted(off);
watch(isEditable, (isEditable) => {
  if (isEditable) {
    editable.value = on(createDocumentResource({
      doctype: "Booking Resource",
      name: res.data?.name,
    }))
  }
})
async function setValue(values) {
  await editable.value?.setValue.submit(values)
  inEditMode.clear();
  res.reload();
}

const saved = ref(false)

const image = computed(() => res.data?.website_item_data?.website_image)
const title = computed(() => res.data?.website_item_data?.web_item_name || res.data?.name)
useTitle(title)
</script>

<template>
  <BLayout>
    <BLayoutPage v-if="res.data">
      <template v-if="image" #intro>
        <img class="object-cover md:hidden max-h-[30vh] w-full" :src="image">
      </template>

      <header class="flex flex-wrap justify-between gap-2 items-center">
        <BHeader1 class="grow basis-[500px]">
          <BBackButton mobile="show" class="mr-2" />
          <!-- <span>Réserver</span><BDecoDot /> -->
          <span>{{ title }}</span>
        </BHeader1>
        <div class="shrink-0 flex items-center gap-2">
          <BButton :to="{name: 'Book', query: { r: resourceId }}" theme="blue" variant="soft" leading-icon="calendar">Réserver</BButton>
          <BSaveButton v-model="saved" />
          <BShareButton />
          <BButton v-if="editable" :href="`/app/booking-resource/${editable?.doc?.name}`" target="_blank" theme="yellow" variant="soft" leading-icon="edit">
            Modifier
          </BButton>
        </div>
      </header>

      <section v-if="image" class="max-md:hidden">
        <img class="rounded object-cover max-h-[50vh] w-full" :src="image">
      </section>

      <!-- <section>
        <div class="grid gap-2" style="grid-template-rows: repeat(1, 100px); grid-template-columns: 1fr 2fr;">
          <BButton theme="blue" variant="soft" size="xl" class="hover:shadow-2xl">
            <div class="grow text-center font-light tracking-normal text-[4vmin]">Réserver</div>
          </BButton>
          <BButton theme="blue" variant="soft" size="xl" class="relative hover:shadow-2xl">
            <div class="absolute inset-0 flex rounded overflow-hidden">
              <img class="object-cover w-full" :src="image">
            </div>
            <div class="absolute inset-0 rounded grid place-items-center bg-black/50">
              <div class="font-light tracking-normal text-[4vmin] text-white">
                Voir les photos
              </div>
            </div>
          </BButton>
        </div>
      </section> -->

      <section v-if="res.data?.website_item_data?.web_long_description">
        <BHeader2 class="mb-1">
          Description

          <div class="inline-flex items-center gap-1 -translate-y-1">
            <BButton v-if="!inEditMode.has('description')" size="sm" theme="blue" variant="soft" trailing-icon="edit" @click="inEditMode.add('description')">
              Modifier
            </BButton>
            <template v-else>
              <BButton size="sm" theme="red" variant="soft" trailing-icon="x" @click="inEditMode.delete('description')">
                Annuler
              </BButton>
              <BButton size="sm" theme="green" variant="soft" trailing-icon="check" @click="setValue({ html_description: editable.doc.html_description })">
                Enregistrer
              </BButton>
            </template>
          </div>
        </BHeader2>

        <BTextEditor class="p-2 border-2 rounded b-outline" autofocus v-if="inEditMode.has('description') && editable.doc" v-model="editable.doc.html_description" />
        <div class="p-2 border-2 rounded" v-else v-html="res.data?.website_item_data?.web_long_description" />
      </section>

      <section v-if="res.data?.services?.length">
        <BHeader2 class="mb-1">{{ ("Services") }}</BHeader2>
        <BLayoutBasicGrid>
          <BResourceService v-for="service in res.data?.services" v-bind="service" />
        </BLayoutBasicGrid>
      </section>

      <section v-if="res.data?.prices?.length">
        <BHeader2 class="mb-1">
          Tarifs proposés
        </BHeader2>
        <BLayoutBasicGrid>
          <BResourcePrice :to="{name: 'Book', query: { r: resourceId, u: price.from_uom }}" v-for="price in res.data?.prices" :price="price" />
        </BLayoutBasicGrid>
      </section>

      <!-- <section v-if="res.data">
        <BHeader2 class="mb-1">
          Choisissez un tarif
        </BHeader2>
        <BLayoutBasicGrid>
          <BResourcePrice :selected="selectedUom == price.from_uom" @click="selectedUom = price.from_uom" v-for="price in res.data?.prices" :price="price" />
        </BLayoutBasicGrid>
        <br>
        <BResourceBookingPicker
          v-model:dateRangeStart="dateRangeStart"
          v-model:bookingStart="dateRangeStart"
          v-model:uom="selectedUom"
          :resource="res.data"
        />
      </section> -->

      <section>
        <BHeader2 class="mb-1">
          Horaires
        </BHeader2>
        <table class="table-auto">
          <tr v-for="s of res.data.schedule">
            <th class="text-start pr-2">
              {{ s[0] }}
            </th>
            <td>
              {{ s[1] }}
            </td>
          </tr>
        </table>
      </section>

      <!-- <pre class="text-2xs">{{ JSON.stringify(res.data, null, 2) }}</pre> -->
    </BLayoutPage>
  </BLayout>
</template>
