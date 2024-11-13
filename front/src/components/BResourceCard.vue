<script setup lang="ts">
import { website_item_t } from "../types";
import { strip } from "@/composables/strip";

defineProps<{ itm: website_item_t }>();

function getPriceText(itm?: website_item_t) {
  return itm?.formatted_resource_price || "";
}

function getCapacityText(itm?: website_item_t) {
  return itm?.formatted_number_of_seats || "";
}

function getTitleText(itm?: website_item_t) {
  return itm.web_item_name || itm.item_name || itm.item_code || "";
}
</script>

<template>
  <BRichCard :title="getTitleText(itm)" :image="itm.website_image" :to="{name:'Resource',params:{resourceId:itm.route}}">
    <template #title>
      {{ getTitleText(itm) }}
    </template>

    <template #subtitle>
      {{ getPriceText(itm) }}
    </template>

    <template #badges>
      <BRichCardBadge v-if="getCapacityText(itm)">
        {{ getCapacityText(itm) }}
      </BRichCardBadge>
    </template>

    <div class="m-2 mt-0 text-sm max-h-16 overflow-hidden overflow-ellipsis line-clamp-4">
      {{ strip(itm.web_long_description || "") }}
    </div>
  </BRichCard>
</template>
