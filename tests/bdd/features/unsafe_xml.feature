Feature: Refuse unsafe or unknown XML
  ddigraph reads files from people it does not know, so it never fetches
  what a file points to, and it says plainly what it cannot read.

  Scenario: An entity holding XML markup is refused
    Given a Codebook file whose DTD declares an entity holding an element
    When I parse it
    Then it is refused with a ValueError that names the entity

  Scenario: An external entity is never read
    Given a Codebook file whose title is an external entity naming a local file
    When I parse it as dataset "external"
    Then no node holds the local file's text

  Scenario: An unknown root names itself
    Given an XML file whose root element is "notDDI"
    When I detect its flavor
    Then it is refused with a ValueError that names "notDDI"
