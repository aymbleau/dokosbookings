<script setup lang="ts">
import { FeatherIcon } from "frappe-ui";
import { BLayoutGrid, BRichCard } from "@/dokos-ui";
import { required_badge_t } from "@/types";
import { computed } from "vue";

const props = defineProps<{
  badges: required_badge_t[];
}>();

const groups = computed(() =>
  props.badges
    .map((badge) => {
      const lms = badge.grant_routes?.lms_course || null;
      const events = badge.grant_routes?.upcoming_events || [];
      const hasRoute = !!lms || events.length > 0;
      return { badge, lms, events, hasRoute };
    })
    .filter((g) => g.badge),
);

function formatDateTime(iso: string): string {
  try {
    return new Date(iso).toLocaleString(undefined, {
      dateStyle: "medium",
      timeStyle: "short",
    });
  } catch {
    return iso;
  }
}
</script>

<template>
  <div class="flex flex-col gap-4">
    <div
      v-for="g in groups"
      :key="g.badge.name"
      class="flex flex-col gap-2"
    >
      <div class="text-sm font-medium text-gray-700">
        Pour obtenir <span class="font-semibold">{{ g.badge.name }}</span>
      </div>

      <div v-if="!g.hasRoute" class="text-sm text-orange-700">
        Aucun parcours d'obtention configuré pour ce badge. Contactez un administrateur.
      </div>

      <BLayoutGrid v-else>
        <BRichCard
          v-if="g.lms"
          :title="g.lms.title"
          :href="g.lms.url"
          :hide-top="true"
          :compact="true"
        >
          <template #subtitle>
            <FeatherIcon name="book-open" class="!size-3 mr-1 inline" />
            Suivre la formation en ligne
          </template>
        </BRichCard>

        <BRichCard
          v-for="ev in g.events"
          :key="ev.name"
          :title="ev.subject"
          :to="{ name: 'Event', params: { id: ev.name } }"
          :hide-top="true"
          :compact="true"
        >
          <template #subtitle>
            <FeatherIcon name="calendar" class="!size-3 mr-1 inline" />
            {{ formatDateTime(ev.starts_on) }}
          </template>
        </BRichCard>
      </BLayoutGrid>
    </div>
  </div>
</template>
