package com.broflixx.cloudstreambridge

import java.net.URI
import kotlinx.serialization.Serializable
import kotlinx.serialization.encodeToString
import kotlinx.serialization.decodeFromString
import kotlinx.serialization.json.Json

@Serializable
data class Request(val op: String, val query: String? = null, val id: String? = null)

@Serializable
data class Movie(
    val id: String,
    val title: String,
    val provider: String,
    val year: Int? = null,
    val overview: String = "",
    val language: String = "",
    val external_ids: Map<String, String> = emptyMap(),
)

@Serializable
data class Source(
    val source_id: String,
    val url: String,
    val kind: String,
    val quality: String = "unknown",
    val language: String = "",
    val subtitles: List<String> = emptyList(),
    val authorized: Boolean = false,
    val playable: Boolean = false,
)

@Serializable
data class Response(
    val ok: Boolean = true,
    val ready: Boolean? = null,
    val message: String? = null,
    val error: String? = null,
    val results: List<Movie> = emptyList(),
    val movie: Movie? = null,
    val sources: List<Source> = emptyList(),
)

interface ApprovedCloudStreamAdapter {
    fun search(query: String): List<Movie>
    fun details(id: String): Movie?
    fun sources(id: String): List<Source>
    fun health(): String = "adapter ready"
}

private val json = Json { ignoreUnknownKeys = true; encodeDefaults = true }

fun main() {
    val adapter = loadApprovedAdapter()
    System.`in`.bufferedReader().useLines { lines ->
        lines.forEach { line ->
            val response = try {
                handle(json.decodeFromString<Request>(line), adapter)
            } catch (error: Exception) {
                Response(ok = false, error = error.message ?: "bridge request failed")
            }
            println(json.encodeToString(response))
            System.out.flush()
        }
    }
}

private fun handle(request: Request, adapter: ApprovedCloudStreamAdapter?): Response = when (request.op) {
    "health" -> Response(ready = adapter != null, message = adapter?.health() ?: "no approved adapter configured")
    "search" -> if (adapter == null) noAdapter() else Response(results = adapter.search(request.query.orEmpty()).filter(::safeMovie))
    "details" -> if (adapter == null) noAdapter() else Response(movie = request.id?.let(adapter::details))
    "sources" -> if (adapter == null) noAdapter() else Response(sources = request.id?.let(adapter::sources).orEmpty().filter(::safeSource))
    else -> Response(ok = false, error = "unsupported operation: ${request.op}")
}

private fun noAdapter() = Response(ok = false, error = "no approved CloudStream adapter configured")

private fun safeMovie(movie: Movie): Boolean = movie.id.isNotBlank() && movie.title.isNotBlank() && movie.provider.isNotBlank()

private fun safeSource(source: Source): Boolean {
    if (!source.authorized || source.kind !in setOf("official_streaming", "public_domain", "authorized_third_party", "local_file")) return false
    return try { URI(source.url).scheme in setOf("http", "https", "file") } catch (_: Exception) { false }
}

private fun loadApprovedAdapter(): ApprovedCloudStreamAdapter? {
    val className = System.getenv("BROFLIXX_CLOUDSTREAM_ADAPTER_CLASS") ?: return null
    if (System.getenv("BROFLIXX_CLOUDSTREAM_ADAPTER_APPROVED") != "1") return null
    return Class.forName(className).getDeclaredConstructor().newInstance() as? ApprovedCloudStreamAdapter
        ?: error("configured adapter does not implement ApprovedCloudStreamAdapter")
}
