<script setup lang="ts">
import { BChevron } from "@/dokos-ui";
import { booking_resource_price_t } from "@/types";

defineProps<{
  price: booking_resource_price_t;
  chevron?: boolean;
}>();
</script>

<template>
  <div class="h-full gap-2 flex items-center truncate">
    <BRichIcon
      :name="price.target_type == 'Minute' ? 'clock' : 'calendar-range'"
      class="size-6"
    />

    <div class="mr-auto font-semibold truncate">
      {{ price.from_uom_label || price.from_uom }}
    </div>

    <BChevron v-if="chevron" :title="__('Click to select this price')" />

    <div class="truncate" :class="chevron && 'mr-4'">
      <BFormattedRate :formattedRate="price.formatted_rate" :hidePrice="Boolean(price.price_doc.hide_price)"/>
    </div>
  </div>
</template>
