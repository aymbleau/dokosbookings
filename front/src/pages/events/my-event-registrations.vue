<script setup lang="ts">
import { formatDateTimeRange } from "@/composables/datetime";
import { useCachedResource } from "@/composables/resource";
import { BButton, BHeader, BLayout, BLayoutPage } from "@/dokos-ui";
import StatusBadge from "@/components/list/StatusBadge.vue";
import { ListView, Tabs } from "frappe-ui";
import { event_registration_t } from "@/types";
import { computed, h, ref, watch } from "vue";
import { useRouter } from "vue-router";

const nextPage = ref("");
const activeTab = ref(0);
const TABS = [
  { label: "À venir", value: "upcoming" },
  { label: "Passées", value: "past" },
];
const filterType = computed(() => TABS[activeTab.value]?.value ?? "upcoming");

const { res: resource } = useCachedResource<{
  results: event_registration_t[];
  next: string;
}>(
  "bookings.ui.api.list_event_registrations",
  computed(() => ({
    after: nextPage.value,
    filter_type: filterType.value,
  })),
);

watch(activeTab, () => {
  nextPage.value = "";
});

const DOCSTATUS_MAP: Record<number, "Draft" | "Confirmed" | "Cancelled"> = {
  0: "Draft",
  1: "Confirmed",
  2: "Cancelled",
};

function docstatusToStatus(docstatus: number) {
  return DOCSTATUS_MAP[docstatus] ?? "Draft";
}

const COLUMNS = [
  {
    label: "Événement",
    getLabel: ({ row }) => row.event_subject || row.event,
  },
  {
    label: "Date",
    getLabel: ({ row }) =>
      row.event_starts_on
        ? formatDateTimeRange(
            new Date(row.event_starts_on),
            row.event_ends_on ? new Date(row.event_ends_on) : undefined,
          )
        : "",
  },
  {
    label: "Inscrit",
    getLabel: ({ row }) => `${row.first_name} ${row.last_name}`,
  },
  {
    label: "Statut",
    prefix: ({ row }) => h(StatusBadge, { status: docstatusToStatus(row.docstatus), variant: "subtle" }),
  },
  {
    label: "Paiement",
    getLabel: ({ row }) => row.payment_status || "-",
  },
];

const router = useRouter();

const options = {
  selectable: false,
  showTooltip: false,
  resizeColumn: false,
  emptyState: {
    title: "Aucune inscription",
    description: "Vous n'avez pas encore d'inscription à un événement.",
  },
  onRowClick: (row) => {
    router.push({
      name: "Event",
      params: {
        id: row.event,
      },
    });
  },
};
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Mes inscriptions" :back-to="{ name: 'Events' }" />
      <Tabs v-model="activeTab" :tabs="TABS" />
      <div v-if="resource?.data">
        <ListView
          :columns="COLUMNS"
          :rows="resource.data.results ?? []"
          :options="options"
          row-key="name"
        />
        <div class="text-center" v-if="resource.data.next">
          <BButton @click="nextPage = resource.data.next"> Afficher plus </BButton>
        </div>
      </div>
    </BLayoutPage>
  </BLayout>
</template>
