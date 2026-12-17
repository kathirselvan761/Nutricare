package com.example.nutricare.notifications

import android.content.Context
import androidx.work.Data
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import com.example.nutricare.model.LocalReminderConfig
import java.util.Calendar
import java.util.concurrent.TimeUnit

object ReminderScheduler {

    private const val PREFS_NAME = "nutricare_local_reminders"
    private const val WORK_BREAKFAST = "nutricare_reminder_breakfast"
    private const val WORK_LUNCH = "nutricare_reminder_lunch"
    private const val WORK_DINNER = "nutricare_reminder_dinner"
    private const val WORK_WATER = "nutricare_reminder_water"
    private const val WORK_SURVEY = "nutricare_reminder_health_survey"

    fun loadConfig(context: Context): LocalReminderConfig {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        return LocalReminderConfig(
            breakfastEnabled = prefs.getBoolean("breakfast_enabled", false),
            breakfastTime = prefs.getString("breakfast_time", "") ?: "",
            lunchEnabled = prefs.getBoolean("lunch_enabled", false),
            lunchTime = prefs.getString("lunch_time", "") ?: "",
            dinnerEnabled = prefs.getBoolean("dinner_enabled", false),
            dinnerTime = prefs.getString("dinner_time", "") ?: "",
            waterEnabled = prefs.getBoolean("water_enabled", false),
            waterIntervalMinutes = prefs.getInt("water_interval_minutes", 120),
            healthSurveyEnabled = prefs.getBoolean("survey_enabled", false),
            healthSurveyIntervalDays = prefs.getInt("survey_interval_days", 7)
        )
    }

    fun saveAndSchedule(context: Context, config: LocalReminderConfig) {
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE).edit()
            .putBoolean("breakfast_enabled", config.breakfastEnabled)
            .putString("breakfast_time", config.breakfastTime)
            .putBoolean("lunch_enabled", config.lunchEnabled)
            .putString("lunch_time", config.lunchTime)
            .putBoolean("dinner_enabled", config.dinnerEnabled)
            .putString("dinner_time", config.dinnerTime)
            .putBoolean("water_enabled", config.waterEnabled)
            .putInt("water_interval_minutes", config.waterIntervalMinutes)
            .putBoolean("survey_enabled", config.healthSurveyEnabled)
            .putInt("survey_interval_days", config.healthSurveyIntervalDays)
            .apply()

        val workManager = WorkManager.getInstance(context)

        scheduleDailyMeal(
            workManager = workManager,
            uniqueName = WORK_BREAKFAST,
            enabled = config.breakfastEnabled,
            timeHhMm = config.breakfastTime,
            title = "Breakfast Reminder",
            message = "Remember to log your breakfast in NutriCare.",
            notificationId = 2001
        )
        scheduleDailyMeal(
            workManager = workManager,
            uniqueName = WORK_LUNCH,
            enabled = config.lunchEnabled,
            timeHhMm = config.lunchTime,
            title = "Lunch Reminder",
            message = "Remember to log your lunch in NutriCare.",
            notificationId = 2002
        )
        scheduleDailyMeal(
            workManager = workManager,
            uniqueName = WORK_DINNER,
            enabled = config.dinnerEnabled,
            timeHhMm = config.dinnerTime,
            title = "Dinner Reminder",
            message = "Remember to log your dinner in NutriCare.",
            notificationId = 2003
        )

        if (config.waterEnabled) {
            val interval = config.waterIntervalMinutes.coerceAtLeast(15).toLong()
            val data = Data.Builder()
                .putString(ReminderWorker.KEY_TITLE, "Water Reminder")
                .putString(ReminderWorker.KEY_MESSAGE, "Time to drink water and stay hydrated.")
                .putInt(ReminderWorker.KEY_NOTIFICATION_ID, 2004)
                .build()
            val req = PeriodicWorkRequestBuilder<ReminderWorker>(interval, TimeUnit.MINUTES)
                .setInputData(data)
                .build()
            workManager.enqueueUniquePeriodicWork(
                WORK_WATER,
                ExistingPeriodicWorkPolicy.UPDATE,
                req
            )
        } else {
            workManager.cancelUniqueWork(WORK_WATER)
        }

        if (config.healthSurveyEnabled) {
            val days = config.healthSurveyIntervalDays.coerceAtLeast(1).toLong()
            val data = Data.Builder()
                .putString(ReminderWorker.KEY_TITLE, "Health Survey Reminder")
                .putString(ReminderWorker.KEY_MESSAGE, "Keep your NutriCare Health Survey up to date.")
                .putInt(ReminderWorker.KEY_NOTIFICATION_ID, 2005)
                .build()
            val req = PeriodicWorkRequestBuilder<ReminderWorker>(days, TimeUnit.DAYS)
                .setInputData(data)
                .build()
            workManager.enqueueUniquePeriodicWork(
                WORK_SURVEY,
                ExistingPeriodicWorkPolicy.UPDATE,
                req
            )
        } else {
            workManager.cancelUniqueWork(WORK_SURVEY)
        }
    }

    private fun scheduleDailyMeal(
        workManager: WorkManager,
        uniqueName: String,
        enabled: Boolean,
        timeHhMm: String,
        title: String,
        message: String,
        notificationId: Int
    ) {
        val parsed = parseHhMm(timeHhMm)
        if (!enabled || parsed == null) {
            workManager.cancelUniqueWork(uniqueName)
            return
        }

        val initialDelayMs = computeInitialDelayMs(parsed.first, parsed.second)
        val data = Data.Builder()
            .putString(ReminderWorker.KEY_TITLE, title)
            .putString(ReminderWorker.KEY_MESSAGE, message)
            .putInt(ReminderWorker.KEY_NOTIFICATION_ID, notificationId)
            .build()

        val request = PeriodicWorkRequestBuilder<ReminderWorker>(24, TimeUnit.HOURS)
            .setInitialDelay(initialDelayMs, TimeUnit.MILLISECONDS)
            .setInputData(data)
            .build()

        workManager.enqueueUniquePeriodicWork(
            uniqueName,
            ExistingPeriodicWorkPolicy.UPDATE,
            request
        )
    }

    internal fun parseHhMm(value: String): Pair<Int, Int>? {
        val parts = value.trim().split(":")
        if (parts.size != 2) return null
        val hour = parts[0].toIntOrNull() ?: return null
        val minute = parts[1].toIntOrNull() ?: return null
        if (hour !in 0..23 || minute !in 0..59) return null
        return hour to minute
    }

    private fun computeInitialDelayMs(hour: Int, minute: Int): Long {
        val now = Calendar.getInstance()
        val target = Calendar.getInstance().apply {
            set(Calendar.HOUR_OF_DAY, hour)
            set(Calendar.MINUTE, minute)
            set(Calendar.SECOND, 0)
            set(Calendar.MILLISECOND, 0)
            if (before(now)) {
                add(Calendar.DAY_OF_YEAR, 1)
            }
        }
        return (target.timeInMillis - now.timeInMillis).coerceAtLeast(0L)
    }
}
