<script setup lang="ts">
import { website_item_t } from "../types";
import { strip } from "@/composables/strip";
import { BRichCard, BRichCardBadge } from "@/dokos-ui";
import { FeatherIcon } from "frappe-ui";

defineProps<{
  itm: website_item_t;
  compact?: boolean;
}>();

function getPriceText(itm?: website_item_t) {
  return itm?.formatted_resource_price || "";
}

function getCapacityText(itm?: website_item_t) {
  return itm?.formatted_number_of_seats || "";
}

function getTitleText(itm?: website_item_t) {
  return itm.web_item_name || itm.item_name || itm.item_code || "";
}

function getBadgeRequirementText(itm: website_item_t): string {
  const n = itm.required_badges?.length ?? 0;
  if (!n) return "";
  return n === 1 ? "Badge requis" : `${n} badges requis`;
}
</script>

<template>
  <BRichCard
    :compact="compact"
    :title="getTitleText(itm)"
    :image="itm.website_image"
    :to="{ name: 'Resource', params: { resourceId: itm.route } }"
  >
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
      <BRichCardBadge
        v-if="itm.required_badges?.length"
        :title="getBadgeRequirementText(itm)"
      >
        <FeatherIcon name="award" class="!size-3 mr-1 inline" />
        {{ getBadgeRequirementText(itm) }}
      </BRichCardBadge>
    </template>

    <template #chips>
      <BRichCardBadge
        class="invert opacity-90"
        v-if="itm.resource?.group ?? itm.item_group"
      >
        {{ itm.resource?.group ?? itm.item_group }}
      </BRichCardBadge>
    </template>

    <div
      v-if="!compact"
      class="m-2 mt-0 text-sm max-h-16 overflow-hidden overflow-ellipsis line-clamp-4"
    >
      {{ strip(itm.web_long_description || "") }}
    </div>
  </BRichCard>
</template>
