<template>
  <div class="app-shell">
    <aside class="app-side">
      <h1 class="app-title">实验室样本流转台</h1>
      <nav class="nav-list">
        <RouterLink v-for="item in navItems" :key="item.path" :to="item.path" class="nav-item">
          {{ item.label }}
        </RouterLink>
      </nav>
    </aside>
    <main class="app-main">
      <header class="app-head">
        <span class="head-desc">采样员、检测员与审核人围绕样本从采集到报告签发逐环交接，任何复测和销毁都要有可回查的记录。</span>
      </header>
      <RouterView :key="$route.path" />
    </main>
  </div>
</template>

<script setup lang="ts">
const navItems = [{ label: "运营概览", path: "/" }, { label: "课题登记", path: "/project" }, { label: "采样任务", path: "/task" }, { label: "样本登记", path: "/sample" }, { label: "接收单", path: "/receive" }, { label: "检测项目", path: "/item" }, { label: "仪器排程", path: "/instrument" }, { label: "试剂领用", path: "/reagent" }, { label: "质控记录", path: "/qc" }, { label: "结果审核", path: "/result" }, { label: "报告签发", path: "/report" }, { label: "复测申请", path: "/retest" }, { label: "存储位置", path: "/storage" }, { label: "交接记录", path: "/handover" }, { label: "异常处理", path: "/abnormal" }, { label: "留样管理", path: "/retain" }, { label: "样本销毁", path: "/dispose" }, { label: "方法版本", path: "/method" }, { label: "检测批次", path: "/batch" }, { label: "设备校准", path: "/calibration" }, { label: "归档单", path: "/archive" }]
</script>
