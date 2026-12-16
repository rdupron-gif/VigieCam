package com.vigiecam.mobile

import android.content.Context
import android.util.Log
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/** Lecture/écriture de la liste des caméras (JSON dans le stockage privé de l'app). */
class CameraStore(context: Context) {

    private val file = File(context.filesDir, "cameras.json")

    fun load(): MutableList<Camera> {
        if (!file.isFile) return mutableListOf()
        return try {
            val root = JSONObject(file.readText())
            val array = root.optJSONArray("cameras") ?: JSONArray()
            (0 until array.length()).mapNotNull { index ->
                val json = array.optJSONObject(index) ?: return@mapNotNull null
                val password = Secrets.decrypt(json.optString("password"))
                Camera.fromJson(json, password)
            }.toMutableList()
        } catch (error: Exception) {
            Log.w(TAG, "lecture de $file impossible", error)
            mutableListOf()
        }
    }

    fun save(cameras: List<Camera>): Boolean = try {
        val array = JSONArray()
        cameras.forEach { array.put(it.toJson(Secrets.encrypt(it.password))) }
        val root = JSONObject().put("version", 1).put("cameras", array)
        val temporary = File(file.parentFile, "cameras.json.tmp")
        temporary.writeText(root.toString())
        if (file.exists()) file.delete()
        temporary.renameTo(file)
    } catch (error: Exception) {
        Log.w(TAG, "écriture de $file impossible", error)
        false
    }

    companion object {
        private const val TAG = "VigieCam.Store"
    }
}

/** Réglages légers (SharedPreferences). */
class Prefs(context: Context) {

    private val prefs = context.getSharedPreferences("vigiecam", Context.MODE_PRIVATE)

    var cachingMillis: Int
        get() = prefs.getInt(KEY_CACHING, 400)
        set(value) = prefs.edit().putInt(KEY_CACHING, value).apply()

    var hardwareDecoding: Boolean
        get() = prefs.getBoolean(KEY_HWDEC, true)
        set(value) = prefs.edit().putBoolean(KEY_HWDEC, value).apply()

    var keepScreenOn: Boolean
        get() = prefs.getBoolean(KEY_SCREEN_ON, true)
        set(value) = prefs.edit().putBoolean(KEY_SCREEN_ON, value).apply()

    companion object {
        private const val KEY_CACHING = "caching"
        private const val KEY_HWDEC = "hwdec"
        private const val KEY_SCREEN_ON = "keep_screen_on"
    }
}
