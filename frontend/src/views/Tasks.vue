<template>
  <div class="page">
    <TaskList />
    <InstalledList />
  </div>
</template>

<script setup>
import TaskList from '../components/software/TaskList.vue'
import InstalledList from '../components/software/InstalledList.vue'
</script>

<style scoped>
.page { display:flex; flex-direction:column; gap:20px; }
</style>
