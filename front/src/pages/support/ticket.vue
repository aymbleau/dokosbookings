<script setup lang="ts">
import { computed, ref } from "vue";
import BTicketForm from "@/components/BTicketForm.vue";
import { BLayout, BLayoutPage } from "@/dokos-ui";
import { createResource } from "frappe-ui";
import { useRouter } from "vue-router";

const router = useRouter();

const props = defineProps<{ id: string }>();

const issue = ref(props.id)

const ticket_detail = createResource({
	auto: true,
	url: "bookings.ui.api.get_ticket_details",
	cache: ["bookings.ui.api.get_ticket_details", `IssueDetails-${issue.value}`],
	params: {
		issue_id: issue.value
	}
});

const status = computed(() => ticket_detail?.data?.status);

const refresh = async (id) => {
  if (id && !router.currentRoute.value.params.id != id) {
    issue.value = id;
    await router.replace({ name: "Ticket", params: {id: id } });
  }

    ticket_detail.fetch({
      issue_id: issue.value
    })
}


</script>

<template>
  <BLayout>
    <BLayoutPage>
      <main>
        <BTicketForm :id="id" :status="status" @refresh-ticket="refresh"/>
      </main>
    </BLayoutPage>
  </BLayout>
</template>
