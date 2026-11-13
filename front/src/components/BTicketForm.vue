<script setup lang="ts">
import BGenericForm from "./BGenericForm.vue";
import BIssueComments from "./BIssueComments.vue";
import { BHeader2 } from "@/dokos-ui";
import StatusBadge from "./list/StatusBadge.vue";

const props = defineProps<{ id: string, status?: 'Open' | 'Replied' | 'Resolved' | 'On Hold' | 'Closed' }>();

const emit = defineEmits(['refreshTicket'])

const afterSave = async (doc) => {
  emit("refreshTicket", doc.name)
}

</script>

<template>
  <BHeader2 v-if="!status">
    {{ __("New request") }}
  </BHeader2>
  <BHeader2 v-else>
    <span class="mr-5">{{ __("Ticket no. {0}", [props.id]) }}</span>
    <StatusBadge :status="status" />
  </BHeader2>
  <BGenericForm
    url="bookings.ui.api.get_issue_details"
    :params="{ issue_id: props.id }"
    childSize="500px"
    @saved="afterSave"
  />
  <BIssueComments :id="id" v-if="status"/>
</template>
