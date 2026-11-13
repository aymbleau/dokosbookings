<script setup lang="ts">
import { BHeader2 } from "@/dokos-ui";
import { resource_schedule_t } from "@/types";
import { computed } from "vue";

const props = defineProps<{
  schedule?: resource_schedule_t[];
}>();

// A single schedule needs no unit label: it applies to every price.
const isSingle = computed(() => props.schedule?.length === 1);

function unitsLabel(group: resource_schedule_t) {
  return group.uoms.join(", ");
}
</script>

<template>
  <section v-if="schedule?.length">
    <BHeader2 class="mb-1"> {{ __("Opening hours") }} </BHeader2>

    <div :class="!isSingle && 'grid gap-4 grid-cols-[repeat(auto-fill,minmax(280px,1fr))]'">
      <div
        v-for="group in schedule"
        :key="unitsLabel(group)"
        :class="!isSingle && 'p-3 border-2 rounded'"
      >
        <div
          v-if="!isSingle"
          class="flex items-center gap-2 pb-2 mb-2 border-b font-semibold"
          aria-hidden="true"
        >
          <BRichIcon
            :name="group.target_type == 'Minute' ? 'clock' : 'calendar-range'"
            class="size-6"
          />
          {{ unitsLabel(group) }}
        </div>

        <table class="table-auto tabular-nums">
          <caption v-if="!isSingle" class="sr-only">
            {{ unitsLabel(group) }}
          </caption>
          <tbody>
            <tr v-for="row in group.rows" :key="row.days">
              <th scope="row" class="text-start align-top pr-4 whitespace-nowrap">
                {{ row.days }}
              </th>
              <td>
                {{ row.ranges.join(" · ") }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>
</template>
