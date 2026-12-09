class Foo constructor(  val  x : Int ){
fun bar(  ){
val a=arrayOf()
val l =listOf()
val m= mapOf()
val q  =sequenceOf()
val s=  setOf()
println( a.size+l.size +m.size+ q.count()  +s.size +x )
}
}

fun main( ){  println(  "Hello world"  )  }

fun pair( ){
val [ first,second ]= Pair(1,2)
println( first+second )
}
